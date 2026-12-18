#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
v1.2.0 用神分析驗收測試（依 GPT 監督規格十項）
合成盤面獨立驗證，不循環引用引擎函式作預期。
"""

import sys
from qimen_spec_reference import (analyze_yongshen, xun_of, paipan,
                                  get_palace_strength, get_stem_strength,
                                  get_door_strength, get_star_strength,
                                  YONGSHEN_TABLE)

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        print(f"FAIL: {name} {detail}")


GONG_NAME = {1: "坎一宮", 2: "坤二宮", 3: "震三宮", 4: "巽四宮",
             5: "中五宮", 6: "乾六宮", 7: "兌七宮", 8: "艮八宮", 9: "離九宮"}
GONG_DIR = {1: "北", 2: "西南", 3: "東", 4: "東南", 5: "中",
            6: "西北", 7: "西", 8: "東北", 9: "南"}


def full_board(month_gz="戊子", day_gz="乙亥", time_gz="庚辰",
               sky=None, doors=None, stars=None, gods=None, kong=(),
               patterns=None, board_patterns=None, earth=None):
    sky = sky or {g: [] for g in range(1, 10)}
    doors = doors or {g: "休門" for g in range(1, 10)}
    stars = stars or {g: [] for g in range(1, 10)}
    gods = gods or {g: "值符" for g in range(1, 10)}
    patterns = patterns or {}
    earth = earth or {g: "乙" for g in range(1, 10)}
    palaces = {}
    for g in range(1, 10):
        palaces[str(g)] = {
            "宮名": GONG_NAME[g], "方位": GONG_DIR[g],
            "地盤干": earth.get(g, "乙"), "天盤干": list(sky.get(g, [])),
            "九星": list(stars.get(g, [])), "八門": doors.get(g, "休門"),
            "八神": gods.get(g, ""), "空亡": g in kong,
            "本宮格局": list(patterns.get(g, [])), "十干克應": [],
            "暗干": "", "宮藏干": [],
        }
    return {
        "輸入": {"四柱": {"年柱": "乙巳", "月柱": month_gz,
                          "日柱": day_gz, "時柱": time_gz}},
        "節氣": {"陰陽遁": "陽遁"},
        "值符": {"星": "天蓬", "原宮": 1, "寄宮": 1, "最終落宮": 1},
        "值使": {"門": "休門", "原宮": 1, "寄宮": 1, "最終落宮": 1},
        "格局": {"全盤": board_patterns or []},
        "九宮": palaces,
    }


# ---- 1. 各事項取用規則獨立測試（獨立預期表）----
EXPECT_TABLE = {
    "事業": ([("門", "開門"), ("日干",)], [("值符",), ("時干",)]),
    "創業": ([("門", "開門"), ("門", "生門")], [("干", "戊"), ("日干",), ("值使",)]),
    "商業求財": ([("門", "生門"), ("干", "戊")], [("日干",), ("門", "開門")]),
    "貴人": ([("門", "休門"), ("值符",)], [("門", "生門"), ("星", "天輔"), ("神", "太陰")]),
    "商業合作": ([("神", "六合"), ("日干",)], [("時干",), ("門", "開門"), ("門", "生門")]),
    "感情": ([("干", "乙"), ("干", "庚")], [("神", "六合"), ("日干",)]),
    "認識新對象": ([("神", "六合"), ("日干",), ("對象",)], [("門", "休門"), ("門", "景門")]),
    "寫作編劇": ([("星", "天輔"), ("門", "景門")], [("干", "丁"), ("門", "杜門")]),
    "獨立深度創作": ([("門", "杜門"), ("星", "天輔")], [("神", "太陰"), ("神", "九地")]),
    "影像製作": ([("門", "景門"), ("日干",)], [("星", "天輔"), ("干", "丁"), ("值使",)]),
    "技術研發": ([("星", "天心"), ("門", "杜門")], [("星", "天輔"), ("日干",)]),
    "作品發布": ([("門", "景門"), ("門", "開門")], [("神", "九天"), ("值使",)]),
    "出行擇方": ([("目的宮",)], [("日干",), ("時干",)]),
}
check("取用表事項數 13", len(YONGSHEN_TABLE) == len(EXPECT_TABLE))
for purpose, (mains, auxs) in EXPECT_TABLE.items():
    t = YONGSHEN_TABLE[purpose]
    check(f"取用 {purpose} 主要", [tuple(x) for x in t["主要"]] == mains)
    check(f"取用 {purpose} 輔助", [tuple(x) for x in t["輔助"]] == auxs)
try:
    analyze_yongshen(full_board(), "未知事項")
    check("未知事項拒絕", False)
except ValueError:
    check("未知事項拒絕", True)

# ---- 2. 六甲日／時／年遁藏測試（獨立預期）----
XUN_EXPECT = [("甲子", "戊"), ("甲戌", "己"), ("甲申", "庚"),
              ("甲午", "辛"), ("甲辰", "壬"), ("甲寅", "癸")]
for xun, yi in XUN_EXPECT:
    name, got = xun_of(xun)
    check(f"旬首 {xun}→{name}遁{yi}", name == xun and got == yi)
# 非甲干支歸屬正確：壬辰在甲申旬、癸卯在甲午旬
check("壬辰屬甲申旬", xun_of("壬辰") == ("甲申", "庚"))
check("癸卯屬甲午旬", xun_of("癸卯") == ("甲午", "辛"))
# 日干甲：遁儀後查天盤（日柱甲子→戊落宮）
b = full_board(day_gz="甲子", sky={7: ["戊"], 3: ["乙"]})
a = analyze_yongshen(b, "商業合作")
check("日干甲遁戊定位", a["用神"]["本人"]["落宮"] == 7
      and a["用神"]["本人"]["名"] == "戊")

# ---- 3. 男女乙庚角色測試（不因問事者性別對調）----
b = full_board(sky={3: ["乙"], 7: ["庚"]})
a1 = analyze_yongshen(b, "感情")
a2 = analyze_yongshen(b, "感情", subject_ganzhi="庚午")
check("感情主用固定乙庚", [m["名"] for m in a1["用神"]["主要用神"]] == ["乙", "庚"])
check("問事者換日干不對調", [m["名"] for m in a2["用神"]["主要用神"]] == ["乙", "庚"])
check("乙落宮定位", a1["用神"]["主要用神"][0]["落宮"] == 3)
check("庚落宮定位", a1["用神"]["主要用神"][1]["落宮"] == 7)
check("元靈經出處標註", "元靈經" in a1["規則來源"][0])

# ---- 4. 主客五行生剋方向測試（日干宮視角）----
# 日干乙落震三(木)，開門落乾六(金)：金克金? 金克木＝用神克日干宮→克我
b = full_board(day_gz="乙亥", sky={3: ["乙"]},
               doors={**{g: "休門" for g in range(1, 10)}, 6: "開門"})
a = analyze_yongshen(b, "事業")
k = [x for x in a["宮位生剋"] if x["用神"].startswith("開門")]
check("用神克日干宮＝克我", k and k[0]["關係"] == "克我"
      and "壓力" in k[0]["判讀方向"])
# 開門落震三(木)與日干宮比和
b = full_board(day_gz="乙亥", sky={3: ["乙"]},
               doors={**{g: "休門" for g in range(1, 10)}, 3: "開門"})
a = analyze_yongshen(b, "事業")
k = [x for x in a["宮位生剋"] if x["用神"].startswith("開門")]
check("同宮比和", k and k[0]["關係"] == "比和" and k[0]["同宮"])
# 生門落離九(火)，日干宮震三(木)：木生火＝我生
b = full_board(day_gz="乙亥", sky={3: ["乙"]},
               doors={**{g: "休門" for g in range(1, 10)}, 9: "生門"})
a = analyze_yongshen(b, "商業求財")
k = [x for x in a["宮位生剋"] if x["用神"].startswith("生門")]
check("日干宮生用神＝我生", k and k[0]["關係"] == "我生"
      and "付出" in k[0]["判讀方向"])

# ---- 5. 宮位／天干／八門／九星旺衰獨立測試（申月金令）----
check("申月天心金旺", get_star_strength("天心", "申")["旺衰"] == "旺")
check("申月天蓬水相", get_star_strength("天蓬", "申")["旺衰"] == "相")
check("申月震三木死（金令克木）", get_palace_strength(3, "申")["旺衰"] == "死")
check("申月坎一水相", get_palace_strength(1, "申")["旺衰"] == "相")
check("申月丙火囚", get_stem_strength("丙", "申")["旺衰"] == "囚")
check("申月庚金旺", get_stem_strength("庚", "申")["旺衰"] == "旺")
check("申月開門金旺", get_door_strength("開門", "申")["旺衰"] == "旺")
check("申月景門火囚", get_door_strength("景門", "申")["旺衰"] == "囚")
check("午月天英火旺", get_star_strength("天英", "午")["旺衰"] == "旺")
check("午月天心金死", get_star_strength("天心", "午")["旺衰"] == "死")
check("午月震三木休", get_palace_strength(3, "午")["旺衰"] == "休")
check("旺衰附出處", "規則來源" in get_star_strength("天心", "申"))

# ---- 6. 天禽寄宮、雙干定位測試 ----
b = full_board(sky={8: ["天芮干"], 4: ["乙"]})
b["九宮"]["4"]["九星"] = ["天芮", "天禽"]
# 天禽隨天芮落巽四：以星直接查
from qimen_spec_reference import _locate_yongshen
r = _locate_yongshen(b, ("星", "天禽"), "乙亥")
check("天禽隨天芮定位巽四", r["落宮"] == 4)
# 缺星時回 None 不崩
b2 = full_board(sky={4: ["乙"]})
loc = analyze_yongshen(b2, "寫作編劇")
check("缺天輔星不崩且主要含None", any(x is None for x in loc["用神"]["主要用神"]))
# 雙干宮：坤二天盤 [戊,壬]，求戊落宮
b3 = full_board(sky={2: ["戊", "壬"]})
r = _locate_yongshen(b3, ("干", "戊"), "乙亥")
check("雙干宮戊定位坤二", r["落宮"] == 2)

# ---- 7. 空亡及入墓格局整合測試 ----
b = full_board(sky={3: ["乙"], 7: ["庚"]}, kong=(3,),
               patterns={3: [{"名稱": "三奇入墓", "性質": "兇", "細節": ""}]})
a = analyze_yongshen(b, "感情")
mains = a["用神"]["主要用神"]
check("用神空亡標記", mains[0]["落宮"] == 3 and mains[0]["空亡"])
check("空亡入阻礙", any("空亡" in s for s in a["阻礙條件"]))
check("三奇入墓入阻礙", any("三奇入墓" in s for s in a["阻礙條件"]))

# ---- 8. 吉格兇格並存分析測試 ----
b = full_board(day_gz="乙亥", sky={3: ["乙"]},
               doors={**{g: "休門" for g in range(1, 10)}, 3: "開門"},
               patterns={3: [{"名稱": "三奇配吉門", "性質": "吉", "細節": ""},
                             {"名稱": "擊刑", "性質": "兇", "細節": ""}]},
               board_patterns=[{"名稱": "五不遇時", "性質": "兇", "細節": ""}])
a = analyze_yongshen(b, "事業")
check("吉格入支持", any("三奇配吉門" in s for s in a["支持條件"]))
check("兇格入阻礙", any("擊刑" in s for s in a["阻礙條件"])
      and any("五不遇時" in s for s in a["阻礙條件"]))
check("吉兇並存矛盾訊號", any("三奇配吉門" in c or "並見" in c
                                for c in a["矛盾訊號"]))

# ---- 9. 輸出結構符合 GPT 規格 ----
a = analyze_yongshen(full_board(), "事業")
for key in ("analysis_version", "purpose", "rule_profile", "用神", "旺衰分析",
            "宮位生剋", "支持條件", "阻礙條件", "矛盾訊號", "全盤格局",
            "規則來源", "適用限制"):
    check(f"輸出欄位 {key}", key in a)
check("版本 1.2.1", a["analysis_version"] == "1.2.1")
check("rule_profile zenor_default", a["rule_profile"] == "zenor_default")
check("無任意分數", "%" not in str(a) and "成功率" not in str(a))

# ---- 10. 端到端：真實排盤四用途全跑不崩 ----
r = paipan(2026, 1, 1, 7, 13, 0, use_true_solar=False)
for p in ("事業", "商業求財", "感情", "獨立深度創作"):
    try:
        a = analyze_yongshen(r, p)
        check(f"端到端 {p}", a["purpose"] == p)
    except Exception as e:
        check(f"端到端 {p}", False, str(e))
# 出行擇方需方位宮
a = analyze_yongshen(r, "出行擇方", direction_palace=9)
check("出行擇方定位離九", a["用神"]["主要用神"][0]["落宮"] == 9)

# ---- 11. v1.2.1 補完：克應納入、三才分離、年命、乙庚六合、地盤定位 ----
# 十干克應納入用神：戊落坤二、地盤丙 → 本宮克應含青龍返首
b = full_board(sky={2: ["戊"]}, earth={**{g: "乙" for g in range(1, 10)}, 2: "丙"})
b["九宮"]["2"]["十干克應"] = [{"天盤": "戊", "地盤": "丙", "格名": "青龍返首",
                                 "性質": "吉", "五行關係": "地生天"}]
a = analyze_yongshen(b, "商業求財")
wu = next(m for m in a["用神"]["主要用神"] if m and m["名"] == "戊")
check("用神帶本宮克應", any(k["格名"] == "青龍返首" for k in wu["本宮克應"]))
# 三才分離：日干乙落3、時干庚落7、年命乙巳→乙落3
b = full_board(day_gz="乙亥", time_gz="庚辰", sky={3: ["乙"], 7: ["庚"]})
a = analyze_yongshen(b, "事業", year_natal_ganzhi="乙巳")
check("三才欄存在", "三才" in a)
check("三才本人日干定位", a["三才"]["本人日干"]["落宮"] == 3)
check("三才事時干分離", a["三才"]["事時干"]["落宮"] == 7 and a["三才"]["事時干"]["名"] == "庚")
check("年命定位", a["三才"]["年命"]["落宮"] == 3)
# 年命甲依年旬遁：甲子年→戊
b = full_board(sky={3: ["乙"], 7: ["戊"]})
a = analyze_yongshen(b, "事業", year_natal_ganzhi="甲子")
check("年命甲遁戊定位", a["三才"]["年命"]["名"] == "戊" and a["三才"]["年命"]["落宮"] == 7)
# 乙庚六合直接關係
b = full_board(sky={3: ["乙"], 7: ["庚"]}, gods={**{g: "值符" for g in range(1, 10)}, 1: "六合"})
a = analyze_yongshen(b, "感情")
e = a["感情乙庚六合"]
check("感情軸輸出", e is not None)
check("乙vs庚關係（木受金克）", any(r["對"] == "乙vs庚" and r["關係"] == "克我"
                                      for r in e["關係"]))
check("六合vs乙關係（六合生乙＝我生）", any(r["對"] == "六合vs乙" and r["關係"] == "我生"
                                              for r in e["關係"]))
check("六合vs庚關係（金水相生）", any(r["對"] == "六合vs庚" for r in e["關係"]))
# 用神地盤定位：戊天盤落2、地盤戊落5
b = full_board(sky={2: ["戊"]}, earth={**{g: "乙" for g in range(1, 10)}, 5: "戊"})
a = analyze_yongshen(b, "商業求財")
wu = next(m for m in a["用神"]["主要用神"] if m and m["名"] == "戊")
check("用神地盤落宮另存", wu["落宮"] == 2 and wu.get("地盤落宮") == 5)
# 非感情用途不輸出感情軸
a = analyze_yongshen(full_board(sky={3: ["乙"], 7: ["庚"]}), "事業")
check("事業無感情軸", a["感情乙庚六合"] is None)

print(f"\n用神分析測試：通過 {PASS} / 失敗 {FAIL}")
sys.exit(1 if FAIL else 0)
