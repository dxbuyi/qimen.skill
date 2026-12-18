#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
奇門遁甲 v1.3.0 多時辰比較與擇時引擎
依 SPEC_V13_TIMING.md：兩階段結構化擇時（硬性過濾＋字典序排序），
不輸出任一吉兇分數。所有規則複用 qimen_spec_reference v1.2.1。
"""
import argparse
import json
import sys
from datetime import datetime, timedelta

from qimen_spec_reference import (
    paipan, analyze_yongshen, get_stem_strength, LIUYI_JIXING,
)

TIMING_VERSION = "1.3.0"

# 時辰以中段時刻起局，避開時辰交界（子時中段 00:00，Engine 晚子時制已驗證）
SHICHEN_MID = {"子": 0, "丑": 2, "寅": 4, "卯": 6, "辰": 8, "巳": 10,
               "午": 12, "未": 14, "申": 16, "酉": 18, "戌": 20, "亥": 22}
ALL_SHICHEN = list(SHICHEN_MID.keys())

# 旺衰五等（月令標準）：越小越旺
WANGSHUAI_RANK = {"旺": 0, "相": 1, "休": 2, "囚": 3, "死": 4}
# 主客生剋偏好（以日干宮視角）
ZHUKE_RANK = {"生我": 0, "比和": 1, "同宮": 1, "我生": 2, "我克": 3, "克我": 4}

JIXING_NAMES = ("六儀擊刑", "擊刑")
MENPO_NAMES = ("門迫",)
MURU_NAMES = ("三奇入墓", "時干入墓", "天盤干入墓")


def _yongshen_defects(board: dict, analysis: dict) -> tuple:
    """回傳 (出局原因清單, 軟性缺陷計數)。F1～F6 逐條檢查主要用神。"""
    reasons = []
    mains = [m for m in analysis["用神"]["主要用神"] if m]
    month_branch = board["輸入"]["四柱"]["月柱"][1]
    time_gan = board["輸入"]["四柱"]["時柱"][0]

    # F1 主要用神落空亡
    kong = [f"{m['名']}落{m['宮名']}空亡" for m in mains if m.get("空亡")]
    if kong:
        reasons.append("F1 用神空亡：" + "、".join(kong))

    # F2 天干用神逢六儀擊刑（固定宮映射）
    jixing = [f"{m['名']}擊刑於{m['宮名']}" for m in mains
              if m["類型"] == "天干" and LIUYI_JIXING.get(m["名"]) == m["落宮"]]
    if jixing:
        reasons.append("F2 六儀擊刑：" + "、".join(jixing))

    # F3 用神落宮門迫
    menpo = [f"{m['名']}落{m['宮名']}門迫" for m in mains
             if any(n in MENPO_NAMES for n in m.get("本宮格局", []))]
    if menpo:
        reasons.append("F3 門迫：" + "、".join(menpo))

    # F4 五不遇時（全盤格局）
    board_names = [g["名稱"] for g in board["格局"]["全盤"]]
    if "五不遇時" in board_names:
        reasons.append("F4 五不遇時")

    # F5 時干入墓
    if any("入墓" in n and "時干" in n for n in board_names):
        reasons.append(f"F5 時干{time_gan}入墓")

    # F6 天干用神月令死／囚
    siqiu = []
    for m in mains:
        if m["類型"] == "天干":
            s = get_stem_strength(m["名"], month_branch)
            if s["旺衰"] in ("死", "囚"):
                siqiu.append(f"{m['名']}月令{s['旺衰']}")
    if siqiu:
        reasons.append("F6 用神死囚：" + "、".join(siqiu))

    return reasons, len(reasons)


def _yongshen_rank_key(board: dict, analysis: dict) -> tuple:
    """第二階段排序鍵：(旺衰最差等級, -(吉格-兇格), 主客等級)。保守取主要用神中最弱者。"""
    mains = [m for m in analysis["用神"]["主要用神"] if m]
    ranks = []
    for m in mains:
        key = None
        if m["類型"] == "天干":
            key = m.get("干旺衰")
        elif m["類型"] == "八門":
            key = m.get("門旺衰")
        elif m["類型"] == "九星":
            key = m.get("星旺衰")
        ranks.append(WANGSHUAI_RANK.get(key, WANGSHUAI_RANK[m.get("宮旺衰", "休")]))
    worst = max(ranks) if ranks else 9

    juji = 0
    for m in mains:
        juji += sum(1 for k in m.get("本宮克應", []) if k.get("性質") == "吉")
        juji += sum(1 for n in m.get("本宮格局", [])
                    if any(x in n for x in ("三奇得使", "青龍返首", "青龍返顧")))
    xiong = 0
    for m in mains:
        xiong += sum(1 for n in m.get("本宮格局", [])
                     if any(x in "".join(n) for x in ("擊刑", "入墓")) or n in MENPO_NAMES)
    net = juji - xiong

    rel = "比和"
    for g in analysis["宮位生剋"]:
        if mains and g["用神"].startswith(mains[0]["名"]):
            rel = g["關係"]
            break
    return (worst, -net, ZHUKE_RANK.get(rel, 9), rel, net)


def evaluate_moment(dt: datetime, purpose: str, subject: str = None,
                   natal: str = None) -> dict:
    """單一時刻：起局＋用神分析＋缺陷＋排序鍵，回傳結構化記錄。"""
    board = paipan(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)
    analysis = analyze_yongshen(board, purpose, subject_ganzhi=subject,
                                 year_natal_ganzhi=natal)
    reasons, n_defects = _yongshen_defects(board, analysis)
    worst, neg_net, zk_rank, rel, net = _yongshen_rank_key(board, analysis)
    mains = [m for m in analysis["用神"]["主要用神"] if m]
    return {
        "時刻": dt.strftime("%Y-%m-%d %H:%M"),
        "時辰": ALL_SHICHEN[((dt.hour + 1) // 2) % 12],
        "四柱": " ".join(board["輸入"]["四柱"].values()),
        "局": f"{board['節氣']['陰陽遁']}{board['局數']}局（{board['三元']}）",
        "用神": [{"名": m["名"], "類型": m["類型"], "落宮": m["落宮"],
                 "旺衰": m.get("干旺衰") or m.get("門旺衰") or m.get("星旺衰")
                         or m.get("宮旺衰"),
                 "吉格": [k["格名"] for k in m.get("本宮克應", []) if k.get("性質") == "吉"],
                 "缺陷": list(m.get("本宮格局", [])), "空亡": m.get("空亡", False)}
                for m in mains],
        "主客": rel,
        "出局原因": reasons,
        "_key": (n_defects, worst, neg_net, zk_rank, rel, dt),
        "_analysis": analysis,
        "_board": board,
    }


def select_timing(date_from: str, date_to: str, purpose: str,
                  subject: str = None, natal: str = None,
                  shichen: list = None) -> dict:
    """多時辰擇時主流程：批量起局→硬性過濾→字典序排序→建議。"""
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

    candidates = []
    day = d0
    while day <= d1:
        for s in chosen:
            candidates.append(evaluate_moment(day.replace(hour=SHICHEN_MID[s]),
                                              purpose, subject, natal))
        day += timedelta(days=1)

    survivors = [c for c in candidates if not c["出局原因"]]
    excluded = [{"時刻": c["時刻"], "時辰": c["時辰"], "出局原因": c["出局原因"]}
                for c in candidates if c["出局原因"]]

    pool, soft_mode = (survivors, False) if survivors else (candidates, True)
    pool.sort(key=lambda c: c["_key"])

    ranking = []
    for c in pool:
        rec = {k: v for k, v in c.items() if not k.startswith("_")}
        n, worst, neg_net, zk, rel, net = (c["_key"][0], c["_key"][1],
                                             c["_key"][2], c["_key"][3],
                                             c["_key"][4], -c["_key"][2])
        rec["排序依據"] = (f"缺陷{n}＞旺衰{sorted(WANGSHUAI_RANK, key=WANGSHUAI_RANK.get)[worst] if worst < 5 else '—'}"
                           f"＞吉-net{net}＞{rel}")
        ranking.append(rec)

    ties = []
    if len(pool) > 1:
        head = pool[0]["_key"][:4]
        grp = [c["時刻"] for c in pool if c["_key"][:4] == head]
        if len(grp) > 1:
            ties.append(grp)

    out = {
        "timing_version": TIMING_VERSION,
        "purpose": purpose,
        "range": {"from": date_from, "to": date_to},
        "shichen_filter": chosen,
        "candidates_total": len(candidates),
        "無理想時段": soft_mode,
        "excluded": excluded,
        "ranking": ranking,
        "平手組": ties,
        "限制": ["無任意吉兇分數", "排序級序為預設（缺陷→旺衰→吉格→主客→時刻）",
                 "時辰以中段時刻起局", "Horosa 不參與擇時排序驗收"],
    }
    if pool:
        top = pool[0]
        out["建議"] = {
            "時刻": top["時刻"], "時辰": top["時辰"], "四柱": top["四柱"],
            "理由": [f"缺陷 {top['_key'][0]} 條" + ("（無理想時段，軟性降級）" if soft_mode else ""),
                     f"主要用神旺衰不差於 {sorted(WANGSHUAI_RANK, key=WANGSHUAI_RANK.get)[top['_key'][1]]}",
                     f"吉格淨值 {top['_key'][2] * -1}、主客 {top['_key'][4]}"],
        }
    else:
        out["建議"] = None
    return out


def main():
    ap = argparse.ArgumentParser(description="奇門多時辰擇時 v1.3.0")
    ap.add_argument("--purpose", required=True)
    ap.add_argument("--from", dest="date_from", required=True)
    ap.add_argument("--to", dest="date_to", required=True)
    ap.add_argument("--subject", default=None, help="本人日柱干支")
    ap.add_argument("--natal", default=None, help="本人年命干支")
    ap.add_argument("--shichen", default=None, help="如 卯辰巳午未申酉（預設全十二）")
    a = ap.parse_args()
    sc = list(a.shichen) if a.shichen else None
    print(json.dumps(select_timing(a.date_from, a.date_to, a.purpose,
                                    a.subject, a.natal, sc),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
