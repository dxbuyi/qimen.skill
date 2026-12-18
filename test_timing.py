#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.3.0 擇時模組驗收測試（獨立預期；含 GPT 2026-12-18 新增八項）"""
import sys
import random
from datetime import datetime

from qimen_spec_reference import paipan
import qimen_timing as qt
from qimen_timing import (_yongshen_findings, _rank_key, _tie_groups,
                          evaluate_moment, select_timing, compare_time_windows,
                          SHICHEN_MID, PURPOSE_POLICY, POLICY_EXTERNAL,
                          POLICY_STATIC, _classify)

PASS = FAIL = 0


def check(name, cond):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        print(f"FAIL: {name}")


def synth_board(month_zhi="子", time_gan="辛", full_patterns=()):
    return {"輸入": {"四柱": {"年柱": "丙午", "月柱": "庚" + month_zhi,
                             "日柱": "戊辰", "時柱": time_gan + "酉"}},
            "格局": {"全盤": [{"名稱": n} for n in full_patterns]}}


def main_stem(name, gong, gong_name, kong=False, geju=(), keying=()):
    return {"類型": "天干", "名": name, "落宮": gong, "宮名": gong_name,
            "空亡": kong, "本宮格局": list(geju), "干旺衰": "休",
            "本宮克應": list(keying)}


def synth_analysis(mains, contra=()):
    return {"用神": {"主要用神": mains}, "宮位生剋": [], "矛盾訊號": list(contra)}


def findings_with(mains, board=None):
    return _yongshen_findings(board or synth_board(), synth_analysis(mains))


# ---- 1. 批量數核 ----
r = select_timing("2026-12-19", "2026-12-21", "事業", shichen=["卯", "午"])
check("批量數＝3日×2時辰", r["candidates_total"] == 6)
r2 = select_timing("2026-12-19", "2026-12-19", "事業")
check("全十二時辰預設", r2["candidates_total"] == 12)
tot = len(r2["優先候選"]) + len(r2["條件式候選"]) + len(r2["不建議候選"])
check("三類分流無遺漏＝total", tot == r2["candidates_total"])

# ---- 2. F1～F6＋伏吟 逐一觸發（合成盤，正反例） ----
check("F1 觸發", bool(findings_with([main_stem("戊", 3, "震三宮", kong=True)])["F1"]))
check("F1 反例", not findings_with([main_stem("戊", 3, "震三宮")])["F1"])
check("F2 觸發（戊落3）", bool(findings_with([main_stem("戊", 3, "震三宮")])["F2"]))
check("F2 反例（戊落7）", not findings_with([main_stem("戊", 7, "兌七宮")])["F2"])
check("F2 同宮他干不連坐（庚落3非庚宮8）",
      not findings_with([main_stem("庚", 3, "震三宮")])["F2"])
check("F3 觸發", bool(findings_with(
    [main_stem("乙", 4, "巽四宮", geju=["門迫"])])["F3"]))
check("F4 觸發", bool(findings_with([], synth_board(
    full_patterns=["五不遇時"]))["F4"]))
check("F5 觸發", bool(findings_with([], synth_board(
    full_patterns=["時干辛入墓"]))["F5"]))
check("F5 反例", not findings_with([], synth_board())["F5"])
check("F6 觸發（丁子月死）", bool(findings_with([main_stem("丁", 9, "離九宮")])["F6"]))
check("F6 反例（甲子月休）", not findings_with([main_stem("甲", 3, "震三宮")])["F6"])
check("伏吟觸發", bool(findings_with([], synth_board(
    full_patterns=["門伏吟"]))["FUYIN"]))

# ---- 3. 事項策略：同條件不同處置 ----
check("五不遇時：事業排除", POLICY_EXTERNAL["F4"] == "exclude")
check("五不遇時：寫作降級", POLICY_STATIC["F4"] == "demote")
check("F6 一律轉排序不淘汰", all(p["F6"] == "rank" for p in PURPOSE_POLICY.values()))
ev_bus = evaluate_moment(datetime(2026, 12, 20, 6), "事業")
ev_write = evaluate_moment(datetime(2026, 12, 20, 6), "寫作編劇")
check("同時刻兩用途盤面相同",
      ev_bus["_board"]["輸入"]["四柱"] == ev_write["_board"]["輸入"]["四柱"])
pri, con, rej = _classify([{"排除命中": ["F4：五不遇時"], "降級命中": [], "另判記錄": []}])
check("命中排除→不建議", len(rej) == 1 and not pri and not con)
pri, con, rej = _classify([{"排除命中": [], "降級命中": ["F4：五不遇時"], "另判記錄": []}])
check("僅降級→條件式", len(con) == 1 and not rej)
pri, con, rej = _classify([{"排除命中": [], "降級命中": [], "另判記錄": []}])
check("無命中→優先", len(pri) == 1)

# ---- 4. 七維字典序：單維差異決定名次 ----
dt_late = datetime(2026, 12, 20, 6)
k = lambda *x: x + (dt_late,)
check("可行性維壓倒一切", k(0, 4, 2, 2, 4, 0, 3) < k(1, 0, 0, 0, 0, -9, 0))
check("用神旺衰維壓倒阻礙維", k(0, 1, 0, 9, 4, 0, 0) < k(0, 3, 0, 0, 4, -9, 0))
check("空亡（第2維內）壓倒阻礙維", k(0, 1, 1, 0, 4, 0, 0) < k(0, 1, 2, 9, 4, 0, 0))
check("阻礙維壓倒主客維", k(0, 1, 0, 1, 4, 0, 0) < k(0, 1, 0, 3, 0, -9, 0))
check("吉格（負值）多者先", k(0, 1, 0, 0, 4, -3, 0) < k(0, 1, 0, 0, 4, -1, 0))
check("矛盾少者先", k(0, 1, 0, 0, 4, 0, 0) < k(0, 1, 0, 0, 4, 0, 2))

# ---- 5. 吉兇不抵銷＋同宮不重複計 ----
keying_ji = {"天盤": "戊", "地盤": "丙", "格名": "青龍返首", "性質": "吉"}
m1 = main_stem("戊", 2, "坤二宮", keying=[keying_ji], geju=["門迫"])
m2 = main_stem("丙", 2, "坤二宮", keying=[keying_ji])
a_both = synth_analysis([m1, m2], contra=["吉兇並存"])
kb = _rank_key(synth_board(), a_both, {"F2": [], "F3": ["F3x"], "F5": []}, 0, dt_late)
check("同宮同吉格不重複計", kb[5] == -1)
check("吉格與兇並存（吉仍計、不抵銷）", kb[5] < 0 and kb[3] >= 1 and kb[6] == 1)

# ---- 6. 全命中排除：無優先無條件式、理由保留 ----
c_all = [{"排除命中": ["F1：x"], "降級命中": [], "另判記錄": []} for _ in range(3)]
pri, con, rej = _classify(c_all)
check("全命中排除→三類第三", not pri and not con and len(rej) == 3)

# ---- 7. 與直接 paipan 逐欄一致（抽10時刻） ----
random.seed(13)
mismatch = 0
for _ in range(10):
    dt = datetime(2026, 12, random.randint(1, 28),
                  random.choice(list(SHICHEN_MID.values())))
    ev = evaluate_moment(dt, "出行擇方")
    direct = paipan(dt.year, dt.month, dt.day, dt.hour, 0, 0)
    if ev["_board"]["輸入"]["四柱"] != direct["輸入"]["四柱"]:
        mismatch += 1
    if ev["_board"]["局數"] != direct["局數"]:
        mismatch += 1
    for g in "123456789":
        if ev["_board"]["九宮"][g]["天盤干"] != direct["九宮"][g]["天盤干"]:
            mismatch += 1
check("擇時盤面＝直接paipan（10時刻逐欄）", mismatch == 0)

# ---- 8. 跨午夜與晚子時日期歸屬 ----
ev_2330 = evaluate_moment(datetime(2026, 12, 19, 23, 30), "事業")
ev_0030 = evaluate_moment(datetime(2026, 12, 20, 0, 30), "事業")
check("晚子時23:30與翌日00:30日柱相同",
      ev_2330["四柱"].split()[2] == ev_0030["四柱"].split()[2])
check("23:30時辰＝子", ev_2330["時辰"] == "子" and ev_0030["時辰"] == "子")

# ---- 9. 跨節氣瞬間批量（大雪 12-07 10:52 前後） ----
ev_before = evaluate_moment(datetime(2026, 12, 7, 8), "事業")
ev_after = evaluate_moment(datetime(2026, 12, 7, 12), "事業")
d_before = paipan(2026, 12, 7, 8, 0, 0)
d_after = paipan(2026, 12, 7, 12, 0, 0)
check("交節前後各自與paipan一致",
      ev_before["_board"]["節氣"] == d_before["節氣"]
      and ev_after["_board"]["節氣"] == d_after["節氣"])
r_span = select_timing("2026-12-06", "2026-12-08", "事業", shichen=["午"])
check("跨節氣批量3筆完成", r_span["candidates_total"] == 3)

# ---- 10. 本人出生干支獨立（不覆蓋起局日干） ----
ev_n = evaluate_moment(datetime(2026, 12, 20, 6), "事業", natal="甲子")
direct_n = paipan(2026, 12, 20, 6, 0, 0)
check("natal 不覆蓋日柱",
      ev_n["四柱"].split()[2] == " ".join(direct_n["輸入"]["四柱"].values()).split()[2])
check("natal 三才年命仍獨立記錄", ev_n["_analysis"]["三才"]["年命"]["名"] is not None)

# ---- 11. 相同盤面不同問事目的分流差異 ----
r_w = select_timing("2026-12-19", "2026-12-19", "寫作編劇")
r_b = select_timing("2026-12-19", "2026-12-19", "事業")
check("靜態用途存活數≥對外用途",
      len(r_w["優先候選"]) + len(r_w["條件式候選"]) >= len(r_b["優先候選"]))

# ---- 12. 跨兩個以上時辰長時間任務（v1.3.1：逐段評估） ----
cw = compare_time_windows("2026-12-20 06:00", "2026-12-20 18:00", "技術研發",
                           duration_minutes=180, time_mode="clock")
check("長時間窗數＝4", cw["candidates_total"] == 4)
all_windows = cw["優先候選"] + cw["條件式候選"]
check("每窗跨≥2時辰", all(len(c["跨時辰"]) >= 2 for c in all_windows))
check("每窗含中間局逐段評估", all("中間局評估" in c and len(c["中間局評估"]) >= 1
      for c in all_windows))
check("中評含時辰邊界局（午時出現在跨午窗）", any(
      any(s["時辰"] == "午" for s in c["中間局評估"]) for c in all_windows
      if "12:00" in c["時段"] or "09:00–12:00" in c["時段"]))
check("time_mode 標示 clock", cw["time_mode"] == "clock"
      and any("clock" in s for s in cw["限制"]))
cw_avail = compare_time_windows("2026-12-20 06:00", "2026-12-20 18:00", "技術研發",
                                 duration_minutes=180, available_hours=[[14, 18]])
check("整段可用判定：15:00–18:00窗可執行",
      any(c["時段"] == "2026-12-20 15:00–18:00"
          for c in cw_avail["優先候選"] + cw_avail["條件式候選"]
          + cw_avail["不建議候選"]))
check("超出可用時間另列且不入推薦", len(cw_avail["超出可用時間"]) == 3
      and all(c["時段"] != "2026-12-20 15:00–18:00"
              for c in cw_avail["超出可用時間"]))

# ---- 13. 條件全同→並列 ----
c1 = evaluate_moment(datetime(2026, 12, 20, 6), "事業")
c2 = dict(c1)
c2["_key"] = c1["_key"][:7] + (datetime(2026, 12, 21, 6),)
c2["時刻"] = "2026-12-21 06:00"
pool = sorted([c1, c2], key=lambda c: c["_key"])
check("前七維全同→並列成組", len(_tie_groups(pool)) == 1)

# ---- 14. 缺少必要用神資訊不判吉 ----
_orig = qt.analyze_yongshen


def _miss(*a, **kw):
    r = _orig(*a, **kw)
    mains = r["用神"]["主要用神"]
    first = mains[0] if mains else {"類型": "天干", "名": "開門"}
    return dict(r, 用神={"本人": None,
                         "主要用神": [dict(first, 落宮=None, 宮名=None)],
                         "輔助用神": []})


qt.analyze_yongshen = _miss
try:
    ev_un = qt.evaluate_moment(datetime(2026, 12, 20, 6), "事業")
    check("未定位→另判記錄含不判吉",
          any("不判吉" in x for x in ev_un["另判記錄"]))
    check("未定位不入優先（層級非優先）",
          bool(ev_un["另判記錄"]))
finally:
    qt.analyze_yongshen = _orig

# ---- 15. 輸入驗證 ----
try:
    select_timing("2026-12-21", "2026-12-19", "事業")
    check("日期反向報錯", False)
except ValueError:
    check("日期反向報錯", True)
try:
    select_timing("2026-12-19", "2027-02-19", "事業")
    check("超31日報錯", False)
except ValueError:
    check("超31日報錯", True)
try:
    select_timing("2026-12-19", "2026-12-20", "事業", shichen=["龘"])
    check("未知時辰報錯", False)
except ValueError:
    check("未知時辰報錯", True)
try:
    compare_time_windows("2026-12-20 18:00", "2026-12-20 06:00", "事業")
    check("時段反向報錯", False)
except ValueError:
    check("時段反向報錯", True)

# ---- 16. 輸出結構與無分數 ----
r4 = select_timing("2026-12-19", "2026-12-19", "感情", natal="乙巳")
check("輸出含全部欄位", all(k in r4 for k in
      ("timing_version", "purpose", "range", "time_mode", "candidates_total",
       "no_ideal_window", "優先候選", "條件式候選", "不建議候選", "平手組",
       "建議", "限制")))
check("無分數欄位", not any(k in ("分數", "score", "吉兇分")
      for grp in ("優先候選", "條件式候選") for rec in r4[grp] for k in rec))
check("time_mode 預設 true_solar 標示", r4["time_mode"] == "true_solar")

# ---- 17. v1.3.1 六項修正驗證 ----
check("版本 1.3.2", select_timing("2026-12-19", "2026-12-19", "事業",
      shichen=["午"])["timing_version"] == "1.3.2")
# 修正2：subject 不覆蓋用神分析日干
ev_s = evaluate_moment(datetime(2026, 12, 20, 6), "事業", subject="甲子")
day_gan = ev_s["_board"]["輸入"]["四柱"]["日柱"][0]
check("分析視角用當下日干（非出生干）",
      ev_s["_analysis"]["用神"]["本人"]["名"] == day_gan)
check("出生干支另存參考", ev_s["出生干支參考"]["日柱"] == "甲子")
# 修正3：三類互斥（有另判→條件式非優先）
pri, con, rej = _classify([{"排除命中": [], "降級命中": [], "另判記錄": ["用神未定位"]}])
check("有另判不入優先", not pri and len(con) == 1)
r_mx = select_timing("2026-12-19", "2026-12-19", "事業")
t_pri = {c["時刻"] for c in r_mx["優先候選"]}
t_con = {c["時刻"] for c in r_mx["條件式候選"]}
t_rej = {c["時刻"] for c in r_mx["不建議候選"]}
check("三類時刻互斥", not (t_pri & t_con) and not (t_pri & t_rej) and not (t_con & t_rej))
# 修正5：兇性克應參與阻礙計
m_ji = main_stem("戊", 2, "坤二宮")
m_xiong = main_stem("戊", 2, "坤二宮",
                    keying=[{"天盤": "戊", "地盤": "壬", "格名": "青龍入天牢", "性質": "兇"}])
k0 = _rank_key(synth_board(), synth_analysis([m_ji]), {"F2": [], "F3": [], "F5": []}, 0, dt_late)
k1 = _rank_key(synth_board(), synth_analysis([m_xiong]), {"F2": [], "F3": [], "F5": []}, 0, dt_late)
check("兇性克應使阻礙維變差", k1[3] > k0[3])
# 修正6：duration 驗證
for bad_d in (0, -60, 1.5):
    try:
        compare_time_windows("2026-12-20 06:00", "2026-12-20 18:00", "事業",
                             duration_minutes=bad_d)
        check(f"duration={bad_d} 報錯", False)
    except ValueError:
        check(f"duration={bad_d} 報錯", True)

# 修正1：GPT 原例 09:30–13:30 創作，中間午時局必須實際評估
cw_gpt = compare_time_windows("2026-12-20 09:30", "2026-12-20 13:30", "寫作編劇",
                               duration_minutes=240, time_mode="clock")
w0 = (cw_gpt["優先候選"] + cw_gpt["條件式候選"] + cw_gpt["不建議候選"])[0]
seg_zhi = [s["時辰"] for s in w0["中間局評估"]]
check("09:30–13:30 不漏午時局", "午" in seg_zhi and "未" in seg_zhi)
check("中間局含各自四柱", all(len(s["局"]) > 3 for s in w0["中間局評估"]))

# ---- 18. v1.3.2 監督者補強四項 ----
from zoneinfo import ZoneInfo
check("版本 1.3.2（補強版）", cw_gpt["timing_version"] == "1.3.2")
# 補強1：交節精確邊界——冬至 2025-12-21 23:03:05 前後各評一次
cw_jq = compare_time_windows("2025-12-21 22:30", "2025-12-21 23:30", "事業",
                             duration_minutes=60)
wjq = (cw_jq["優先候選"] + cw_jq["條件式候選"] + cw_jq["不建議候選"])[0]
seg_t = [s["時刻"] for s in wjq["中間局評估"]]
check("交節精確時刻入巡邏（23:03）", any(t.endswith("23:03") for t in seg_t))
# 補強2：跨午夜可用區間 [22,2]
cw_md = compare_time_windows("2025-12-21 23:00", "2025-12-22 01:00", "事業",
                             duration_minutes=120, available_hours=[[22, 2]])
check("跨午夜窗 23:00–01:00 可執行", not cw_md["超出可用時間"])
try:
    compare_time_windows("2026-12-20 06:00", "2026-12-20 10:00", "事業",
                         duration_minutes=120, available_hours=[])
    check("空 available_hours 報錯", False)
except ValueError:
    check("空 available_hours 報錯", True)
# 補強3：時區真正參與轉換
te = datetime(2026, 12, 20, 9, 0, tzinfo=ZoneInfo("America/New_York")) \
        .astimezone(ZoneInfo("Asia/Taipei")).replace(tzinfo=None)
cw_tz = compare_time_windows("2026-12-20 09:00", "2026-12-20 10:00", "事業",
                             duration_minutes=60, timezone="America/New_York")
ctz = (cw_tz["優先候選"] + cw_tz["條件式候選"] + cw_tz["不建議候選"])[0]
check("時區轉換至引擎基準時刻", ctz["時刻"] == te.strftime("%Y-%m-%d %H:%M"))
# 補強4：半開區間 [09:00,11:00) 終點不落午時
cw_ho = compare_time_windows("2026-12-20 09:00", "2026-12-20 11:00", "事業",
                             duration_minutes=120)
cho = (cw_ho["優先候選"] + cw_ho["條件式候選"] + cw_ho["不建議候選"])[0]
check("半開區間終點前一分鐘評估（不含午時）", "午" not in cho["跨時辰"])

print(f"\n擇時測試：通過 {PASS} / 失敗 {FAIL}")
sys.exit(1 if FAIL else 0)
