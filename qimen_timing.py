#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
奇門遁甲 v1.3.0 多時辰比較與擇時引擎（GPT 監督者修正版）
兩階段結構化擇時：依事項配置的排除／降級策略＋七維字典序排序。
不輸出任一吉兇分數。規則複用 qimen_spec_reference v1.2.1。
排序維序（GPT 核准）：可行性→用神狀態→主要阻礙→主客生剋→輔助吉格→矛盾訊號→時間（僅展示序）。
"""
import argparse
import json
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from lunar_python import Solar

from qimen_spec_reference import (
    paipan, analyze_yongshen, get_stem_strength, LIUYI_JIXING,
    solar_to_datetime,
)

TIMING_VERSION = "1.3.2"

SHICHEN_MID = {"子": 0, "丑": 2, "寅": 4, "卯": 6, "辰": 8, "巳": 10,
               "午": 12, "未": 14, "申": 16, "酉": 18, "戌": 20, "亥": 22}
ALL_SHICHEN = list(SHICHEN_MID.keys())

WANGSHUAI_RANK = {"旺": 0, "相": 1, "休": 2, "囚": 3, "死": 4}
ZHUKE_RANK = {"生我": 0, "比和": 1, "同宮": 1, "我生": 2, "我克": 3, "克我": 4}

# 不利條件處置：exclude 排除／demote 降級（入條件式候選）／judge 另判（記錄不處置）
POLICY_EXTERNAL = {"F1": "exclude", "F2": "exclude", "F3": "demote",
                   "F4": "exclude", "F5": "demote", "F6": "rank", "FUYIN": "demote"}
POLICY_STATIC = {"F1": "demote", "F2": "demote", "F3": "demote",
                 "F4": "demote", "F5": "judge", "F6": "rank", "FUYIN": "judge"}
# 現代應用預設（GPT 2026-12-18 四列表延伸，非古籍通則）
PURPOSE_POLICY = {
    "事業": POLICY_EXTERNAL, "創業": POLICY_EXTERNAL, "商業求財": POLICY_EXTERNAL,
    "商業合作": POLICY_EXTERNAL, "貴人": POLICY_EXTERNAL, "作品發布": POLICY_EXTERNAL,
    "出行擇方": POLICY_EXTERNAL, "感情": POLICY_EXTERNAL, "認識新對象": POLICY_EXTERNAL,
    "影像製作": POLICY_EXTERNAL,
    "寫作編劇": POLICY_STATIC, "獨立深度創作": POLICY_STATIC, "技術研發": POLICY_STATIC,
}

MENPO_NAMES = ("門迫",)


def _shichen_of(dt: datetime) -> str:
    return ALL_SHICHEN[((dt.hour + 1) // 2) % 12]


def _shichen_span(dt1: datetime, dt2: datetime) -> list:
    """時段跨經的時辰清單（含起訖所在）。"""
    out, t = [], dt1
    while t <= dt2:
        cur = _shichen_of(t)
        if not out or out[-1] != cur:
            out.append(cur)
        t += timedelta(minutes=30)
    return out


def _yongshen_findings(board: dict, analysis: dict) -> dict:
    """逐條檢查 F1～F6＋伏吟，回傳各條件之結構紀錄（同宮同條件去重）。"""
    mains = [m for m in analysis["用神"]["主要用神"] if m]
    month_branch = board["輸入"]["四柱"]["月柱"][1]
    time_gan = board["輸入"]["四柱"]["時柱"][0]
    board_names = [g["名稱"] for g in board["格局"]["全盤"]]

    f1 = sorted({f"{m['名']}落{m['宮名']}空亡" for m in mains if m.get("空亡")})
    f2 = sorted({f"{m['名']}擊刑於{m['宮名']}" for m in mains
                 if m["類型"] == "天干" and LIUYI_JIXING.get(m["名"]) == m["落宮"]})
    f3 = sorted({f"{m['名']}落{m['宮名']}門迫" for m in mains
                 if any(n in MENPO_NAMES for n in m.get("本宮格局", []))})
    f4 = ["五不遇時"] if "五不遇時" in board_names else []
    f5 = [f"時干{time_gan}入墓"] if any("入墓" in n and "時干" in n
                                          for n in board_names) else []
    f6 = sorted({f"{m['名']}月令{get_stem_strength(m['名'], month_branch)['旺衰']}"
                 for m in mains if m["類型"] == "天干"
                 and get_stem_strength(m["名"], month_branch)["旺衰"] in ("死", "囚")})
    fuyin = [n for n in board_names if n in ("伏吟", "門伏吟", "星伏吟")]

    return {"F1": f1, "F2": f2, "F3": f3, "F4": f4, "F5": f5,
            "F6": f6, "FUYIN": fuyin}


def _rank_key(board: dict, analysis: dict, findings: dict, feasible: int,
              dt: datetime) -> tuple:
    """七維字典序（時間僅第7維展示序）：
    ①可行性 ②用神狀態(最差旺衰,空亡數) ③主要阻礙(去重擊刑/門迫/入墓)
    ④主客 ⑤輔助吉格(去重) ⑥矛盾訊號數 ⑦時刻"""
    mains = [m for m in analysis["用神"]["主要用神"] if m]
    ranks = []
    for m in mains:
        key = m.get("干旺衰") or m.get("門旺衰") or m.get("星旺衰") or m.get("宮旺衰")
        ranks.append(WANGSHUAI_RANK.get(key, 9))
    worst = max(ranks) if ranks else 9
    kong_n = sum(1 for m in mains if m.get("空亡"))

    obstacles = set()
    for k in ("F2", "F3", "F5"):
        obstacles.update(findings[k])
    # v1.3.1修正5：兇性十干克應參與阻礙計（同宮同格去重；吉兇並見入矛盾不重複計）
    for m in mains:
        for ky in m.get("本宮克應", []):
            if ky.get("性質") == "兇":
                obstacles.add((m["落宮"], ky["格名"]))
            elif ky.get("性質") not in ("吉", None, ""):
                obstacles.add((m["落宮"], ky["格名"], ky["性質"]))

    rel = "比和"
    for g in analysis["宮位生剋"]:
        if mains and g["用神"].startswith(mains[0]["名"]):
            rel = g["關係"]
            break

    aux = set()
    for m in mains:
        for k in m.get("本宮克應", []):
            if k.get("性質") == "吉":
                aux.add((m["落宮"], k["格名"]))  # 同宮同格名不重複計
        for n in m.get("本宮格局", []):
            if any(x in n for x in ("三奇得使", "青龍返首", "青龍返顧")):
                aux.add((m["落宮"], n))

    contra = len(analysis.get("矛盾訊號", []))
    return (feasible, worst, kong_n, len(obstacles), ZHUKE_RANK.get(rel, 9),
            -len(aux), contra, dt)


def evaluate_moment(dt: datetime, purpose: str, subject: str = None,
                    natal: str = None, time_mode: str = "true_solar",
                    longitude=None) -> dict:
    """單一時刻：起局＋用神分析＋事項策略處置＋排序鍵。
    起局日干一律用該時刻實際日柱；natal 僅作個人參考，不覆蓋日干。"""
    kw = {"use_true_solar": time_mode == "true_solar"}
    if longitude is not None:
        kw["longitude"] = longitude
    board = paipan(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second, **kw)
    # v1.3.1修正2：用神分析以當下日干為視角，出生干支不覆蓋；natal 獨立入三才年命
    analysis = analyze_yongshen(board, purpose, subject_ganzhi=None,
                                 year_natal_ganzhi=natal)
    findings = _yongshen_findings(board, analysis)
    policy = PURPOSE_POLICY[purpose]

    excluded, demoted, noted = [], [], []
    for f, recs in findings.items():
        if not recs:
            continue
        act = policy[f]
        label = f"{f}：" + "、".join(recs)
        if act == "exclude":
            excluded.append(label)
        elif act == "demote":
            demoted.append(label)
        elif act == "judge":
            noted.append(label + "（另判）")

    unlocated = [m["名"] for m in analysis["用神"]["主要用神"]
                 if m and m.get("落宮") is None]
    if unlocated:
        noted.append("用神未定位：" + "、".join(unlocated) + "（資訊不足不判吉）")

    key = _rank_key(board, analysis, findings, 0, dt)
    mains = [m for m in analysis["用神"]["主要用神"] if m]
    rel = next((g["關係"] for g in analysis["宮位生剋"]
                if mains and g["用神"].startswith(mains[0]["名"])), "比和")
    return {
        "時刻": dt.strftime("%Y-%m-%d %H:%M"),
        "時辰": _shichen_of(dt),
        "四柱": " ".join(board["輸入"]["四柱"].values()),
        "局": f"{board['節氣']['陰陽遁']}{board['局數']}局（{board['三元']}）",
        "用神": [{"名": m["名"], "類型": m["類型"], "落宮": m["落宮"],
                 "旺衰": m.get("干旺衰") or m.get("門旺衰") or m.get("星旺衰")
                         or m.get("宮旺衰"),
                 "吉格": sorted({k["格名"] for k in m.get("本宮克應", [])
                               if k.get("性質") == "吉"}),
                 "缺陷": sorted(set(m.get("本宮格局", []))),
                 "空亡": m.get("空亡", False)} for m in mains],
        "主客": rel,
        "出生干支參考": {"日柱": subject, "年命": natal,
                         "說明": "僅作個人參考，不覆蓋當下日干分析"},
        "排除命中": excluded, "降級命中": demoted, "另判記錄": noted,
        "_key": key, "_board": board, "_analysis": analysis,
    }


def _classify(cands: list) -> dict:
    """v1.3.1修正3：三類嚴格互斥。優先＝無排除無降級無另判；
    條件式＝無排除但有降級或另判（含資訊不足）；不建議＝命中排除。"""
    pri = [c for c in cands if not c["排除命中"] and not c["降級命中"]
           and not c["另判記錄"]]
    con = [c for c in cands if not c["排除命中"] and (c["降級命中"] or c["另判記錄"])]
    rej = [c for c in cands if c["排除命中"]]
    assert all(id(a) != id(b) for a in pri for b in con)
    return pri, con, rej


def _pub(c: dict) -> dict:
    return {k: v for k, v in c.items() if not k.startswith("_")}


def _sort(pool: list) -> list:
    return sorted(pool, key=lambda c: c["_key"])


def _tie_groups(pool: list) -> list:
    if len(pool) < 2:
        return []
    head = pool[0]["_key"][:7]
    grp = [c["時刻"] for c in pool if c["_key"][:7] == head]
    return [grp] if len(grp) > 1 else []


def select_timing(date_from: str, date_to: str, purpose: str,
                  subject: str = None, natal: str = None,
                  shichen: list = None, time_mode: str = "true_solar") -> dict:
    """多時辰擇時：批量起局→事項策略分流→七維字典序→三類輸出。"""
    d0 = datetime.strptime(date_from, "%Y-%m-%d")
    d1 = datetime.strptime(date_to, "%Y-%m-%d")
    if d1 < d0:
        raise ValueError("date_to 早於 date_from")
    if (d1 - d0).days > 31:
        raise ValueError("範圍上限 31 日")
    chosen = shichen or ALL_SHICHEN
    bad = [s for s in chosen if s not in SHICHEN_MID]
    if bad:
        raise ValueError(f"未知時辰: {bad}")

    cands = []
    day = d0
    while day <= d1:
        for s in chosen:
            cands.append(evaluate_moment(day.replace(hour=SHICHEN_MID[s]),
                                          purpose, subject, natal, time_mode))
        day += timedelta(days=1)

    pri, con, rej = _classify(cands)
    no_ideal = not pri and not con
    pool = _sort(pri + con) if (pri or con) else _sort(rej)
    top = pool[0] if pool else None

    return {
        "timing_version": TIMING_VERSION,
        "purpose": purpose,
        "range": {"from": date_from, "to": date_to},
        "time_mode": time_mode,
        "shichen_filter": chosen,
        "candidates_total": len(cands),
        "no_ideal_window": no_ideal,
        "優先候選": [_pub(c) for c in _sort(pri)],
        "條件式候選": [_pub(c) for c in _sort(con)],
        "不建議候選": [{"時刻": c["時刻"], "時辰": c["時辰"],
                        "排除命中": c["排除命中"]} for c in _sort(rej)],
        "平手組": _tie_groups(pool),
        "建議": ({"時刻": top["時刻"], "時辰": top["時辰"], "四柱": top["四柱"],
                 "層級": "優先" if top in pri else ("條件式" if top in con else "備選（全數命中排除）"),
                 "保留排除理由": top["排除命中"]} if top else None),
        "限制": ["無任意吉兇分數", "排序＝可行性→用神狀態→阻礙→主客→吉格→矛盾→時間(展示序)",
                 "吉兇不互相抵銷，矛盾保留", "同宮同條件不重複計",
                 "時辰以中段時刻起局", "排除策略為現代應用預設，依事項配置",
                 "Horosa 不參與擇時排序驗收"],
    }


def _board_sig(ev: dict) -> tuple:
    """v1.3.2：局簽名含節氣與月柱，捕捉短窗內交節／交月變化。"""
    b = ev["_board"]
    return (b["輸入"]["四柱"]["月柱"], b["輸入"]["四柱"]["日柱"],
            b["輸入"]["四柱"]["時柱"], b["局數"], b["節氣"]["陰陽遁"],
            b["節氣"]["名稱"])


def _to_engine_dt(dt_local: datetime, timezone: str) -> datetime:
    """v1.3.2：時區真正參與轉換——輸入時刻屬 timezone，轉為引擎 UTC+8 基準。"""
    if timezone == "Asia/Taipei":
        return dt_local
    aware = dt_local.replace(tzinfo=ZoneInfo(timezone))
    return aware.astimezone(ZoneInfo("Asia/Taipei")).replace(tzinfo=None)


def _window_available(cur: datetime, end: datetime, available_hours: list) -> bool:
    """v1.3.2：整段判定＋跨午夜支援（[22,2]＝22:00～翌日02:00）。
    None＝未限定（全天可用）；空陣列＝未指定，報錯不視為全天。"""
    if available_hours is None:
        return True
    if len(available_hours) == 0:
        raise ValueError("available_hours 空陣列不等於全天可用；未限定請傳 None")
    s = cur.hour * 60 + cur.minute
    e = s + int((end - cur).total_seconds() // 60)
    for hs, he in available_hours:
        lo = hs * 60
        hi = he * 60 if he > hs else 1440 + he * 60
        if lo <= s and e <= hi:
            return True
        if he < hs and s < hs and e <= he * 60:
            return True  # 跨午夜區間的午夜後尾段
    return False


def _next_shichen_bound(t: datetime) -> datetime:
    """下一時辰起始界：奇數整點（子時另含 23:00，同為奇數）。"""
    nt = t.replace(minute=0, second=0, microsecond=0)
    if nt <= t:
        nt += timedelta(hours=1)
    while nt.hour % 2 == 0:
        nt += timedelta(hours=1)
    return nt


def _jieqi_moments(t0: datetime, t1: datetime) -> list:
    """窗內全部交節精確時刻（含交月節，節氣表逐筆過濾）。"""
    solar = Solar.fromYmdHms(t1.year, t1.month, t1.day, t1.hour, t1.minute, 0)
    out = []
    for jq in solar.getLunar().getJieQiTable().values():
        try:
            dt = solar_to_datetime(jq)  # 保留秒級精確時刻，截分鐘會落到界前漏判
        except Exception:
            continue
        if t0 < dt <= t1:
            out.append(dt)
    return sorted(set(out))


def compare_time_windows(start_datetime: str, end_datetime: str, purpose: str,
                         duration_minutes: int = 120, timezone: str = "Asia/Taipei",
                         longitude: float = 121.5, time_mode: str = "clock",
                         subject_birth_day: str = None, natal_year: str = None,
                         available_hours: list = None) -> dict:
    """v1.3.2 長時間任務時段比較：
    ①精確邊界切割——時辰界（奇數整點）＋窗內全部交節精確時刻逐點排盤評估，
      局簽名含月柱與節氣；②可用時間整段判定＋跨午夜；③時區真正參與轉換；
    ④半開區間 [start, end)——終點以 end−1 分鐘評估，工作已結束不被下一時辰格局誤降；
    ⑤duration 驗證。超出可用時間的窗移出可執行推薦，另列清單。"""
    if not isinstance(duration_minutes, int) or duration_minutes <= 0:
        raise ValueError("duration_minutes 必須為正整數分鐘")
    if duration_minutes > 24 * 60:
        raise ValueError("duration_minutes 上限 1440")
    t0 = _to_engine_dt(datetime.strptime(start_datetime, "%Y-%m-%d %H:%M"), timezone)
    t1 = _to_engine_dt(datetime.strptime(end_datetime, "%Y-%m-%d %H:%M"), timezone)
    if t1 <= t0:
        raise ValueError("end 必須晚於 start")
    subject = subject_birth_day
    windows = []
    cur = t0
    while cur + timedelta(minutes=duration_minutes) <= t1:
        end = cur + timedelta(minutes=duration_minutes)
        ev = evaluate_moment(cur, purpose, subject=subject, natal=natal_year,
                             time_mode=time_mode, longitude=longitude)
        span = _shichen_span(cur, end - timedelta(minutes=1))
        feasible = 0
        if available_hours is not None:
            feasible = 0 if _window_available(cur, end, available_hours) else 1
        # v1.3.2修正1：精確邊界巡邏——時辰界＋交節時刻逐點評估（含界前一分鐘舊局）
        bmap = {}
        b = _next_shichen_bound(cur)
        while b < end:
            bmap[b] = False
            b = _next_shichen_bound(b + timedelta(minutes=1))
        for p in _jieqi_moments(cur, end):
            bmap[p] = True
        bounds = sorted((p, jq) for p, jq in bmap.items() if cur < p < end)
        seg_evals, prev_sig = [], _board_sig(ev)
        for p, is_jq in bounds:
            pre = evaluate_moment(p - timedelta(minutes=1), purpose, subject=subject,
                                  natal=natal_year, time_mode=time_mode, longitude=longitude)
            if _board_sig(pre) != prev_sig:
                seg_evals.append(pre)
                prev_sig = _board_sig(pre)
            se = evaluate_moment(p, purpose, subject=subject, natal=natal_year,
                                 time_mode=time_mode, longitude=longitude)
            if is_jq or _board_sig(se) != prev_sig:
                # 交節界強制留痕（引擎採日粒度換局時簽名可能不變，仍需證明有查）
                if is_jq:
                    se = dict(se)
                    se["交節驗證"] = True
                seg_evals.append(se)
                prev_sig = _board_sig(se)
        # v1.3.2修正（半開區間）：終點以 end−1 分鐘評估，不含終點本身
        ev_end = evaluate_moment(end - timedelta(minutes=1), purpose, subject=subject,
                                  natal=natal_year, time_mode=time_mode, longitude=longitude)
        if _board_sig(ev_end) != prev_sig:
            seg_evals.append(ev_end)
        excluded, demoted, noted = (list(ev["排除命中"]), list(ev["降級命中"]),
                                     list(ev["另判記錄"]))
        for se in seg_evals:
            tag = f"{se['時辰']}段"
            excluded += [f"{tag}{x}" for x in se["排除命中"]]
            demoted += [f"{tag}{x}" for x in se["降級命中"]]
            noted += [f"{tag}{x}" for x in se["另判記錄"]]
        extra = sum(len(se["排除命中"]) + len(se["降級命中"]) for se in seg_evals)
        rec = dict(ev)
        rec["時段"] = f"{cur:%Y-%m-%d %H:%M}–{end:%H:%M}"
        rec["跨時辰"] = span
        rec["中間局評估"] = [{"時刻": se["時刻"], "時辰": se["時辰"], "局": se["局"],
                             "交節驗證": se.get("交節驗證", False),
                             "排除命中": se["排除命中"], "降級命中": se["降級命中"],
                             "另判記錄": se["另判記錄"]} for se in seg_evals]
        rec["排除命中"], rec["降級命中"], rec["另判記錄"] = excluded, demoted, noted
        rec["可行性"] = "整段可用" if feasible == 0 else "超出可用時間"
        rec["_feasible"] = feasible
        rec["_key"] = (feasible, ev["_key"][1], ev["_key"][2],
                       ev["_key"][3] + extra) + ev["_key"][4:7] + (cur,)
        windows.append(rec)
        cur = end

    execable = [w for w in windows if w["_feasible"] == 0]
    overflow = [{"時段": w["時段"], "原因": "未完整落在可用時間區間"}
                for w in windows if w["_feasible"] == 1]
    pri, con, rej = _classify(execable)
    pool = _sort(pri + con) if (pri or con) else _sort(rej)
    top = pool[0] if pool else None
    top_tier = ("優先" if top in pri else "條件式") if (pri or con) else "備選（全數命中排除）"
    return {
        "timing_version": TIMING_VERSION,
        "mode": "compare_time_windows",
        "purpose": purpose, "time_mode": time_mode, "timezone": timezone,
        "duration_minutes": duration_minutes,
        "range": {"from": start_datetime, "to": end_datetime},
        "candidates_total": len(windows),
        "no_ideal_window": not pri and not con,
        "優先候選": [_pub(c) for c in _sort(pri)],
        "條件式候選": [_pub(c) for c in _sort(con)],
        "不建議候選": [{"時段": c["時段"], "時刻": c["時刻"], "跨時辰": c["跨時辰"],
                        "排除命中": c["排除命中"],
                        "中間局評估": c["中間局評估"]}
                        for c in _sort(rej)],
        "超出可用時間": overflow,
        "平手組": _tie_groups(pool),
        "建議": ({"時段": top["時段"], "四柱": top["四柱"], "層級": top_tier,
                 "理由": [f"層級={top_tier}",
                          f"跨時辰 {'、'.join(top['跨時辰'])}",
                          f"逐段評估 {len(top['中間局評估']) + 1} 局"]} if top else None),
        "限制": ["無任意吉兇分數", "個人出生干支僅作參考，起局日干用時刻實際日柱",
                 "時段依精確邊界切割逐段實際排盤（時辰界＋交節精確時刻）",
                 "長時間任務採半開區間 [起, 訖)，終點以前一分鐘評估",
                 "超出可用時間之窗不列入可執行推薦",
                 f"time_mode={time_mode}（clock 未經真太陽時校正）"],
    }


def main():
    ap = argparse.ArgumentParser(description="奇門多時辰擇時 v1.3.2")
    ap.add_argument("--purpose", required=True)
    ap.add_argument("--from", dest="date_from", required=True)
    ap.add_argument("--to", dest="date_to", required=True)
    ap.add_argument("--subject", default=None, help="本人日柱干支（參考）")
    ap.add_argument("--natal", default=None, help="本人年命干支（參考）")
    ap.add_argument("--shichen", default=None, help="如 卯辰巳午未申酉（預設全十二）")
    ap.add_argument("--time-mode", dest="time_mode", default="true_solar",
                    choices=["clock", "true_solar"])
    ap.add_argument("--duration", type=int, default=None,
                    help="長時間任務分鐘數（啟用 compare_time_windows）")
    a = ap.parse_args()
    sc = list(a.shichen) if a.shichen else None
    if a.duration:
        print(json.dumps(compare_time_windows(
            f"{a.date_from} 06:00", f"{a.date_to} 22:00", a.purpose,
            duration_minutes=a.duration, time_mode=a.time_mode,
            subject_birth_day=a.subject, natal_year=a.natal),
            ensure_ascii=False, indent=2))
    else:
        print(json.dumps(select_timing(a.date_from, a.date_to, a.purpose,
                                        a.subject, a.natal, sc, a.time_mode),
                         ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
