#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
格局判斷獨立單元測試（v1.1.1）
以合成盤面直接驗證 analyze_geju() 各規則，不依賴引擎排盤路徑，
避免「用引擎公式驗引擎」的循環驗證。
"""

import sys
from qimen_spec_reference import (analyze_geju, paipan, QILIU_ORDER,
                                  LIUYI_JIXING, STEMS)

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        print(f"FAIL: {name} {detail}")


def make_board(day_gz, time_gz, is_yang, zhi_shi_palace, hidden_yi,
              earth, sky, doors):
    """合成盤面：earth/doors 為 {宮號: 干/門}，sky 為 {宮號: [干]}"""
    GONG_NAME = {1: "坎一宮", 2: "坤二宮", 3: "震三宮", 4: "巽四宮",
                 5: "中五宮", 6: "乾六宮", 7: "兌七宮", 8: "艮八宮", 9: "離九宮"}
    palaces = {}
    for g in range(1, 10):
        palaces[str(g)] = {
            "宮名": GONG_NAME[g],
            "地盤干": earth.get(g, ""),
            "天盤干": list(sky.get(g, [])),
            "八門": doors.get(g, ""),
        }
    return {
        "輸入": {"四柱": {"日柱": day_gz, "時柱": time_gz}},
        "節氣": {"陰陽遁": "陽遁" if is_yang else "陰遁"},
        "值使": {"最終落宮": zhi_shi_palace},
        "隱儀": hidden_yi,
        "九宮": palaces,
    }


def items_of(res, g):
    return [i["名稱"] for i in analyze_geju(res)["逐宮"][g]["格局"]]


def names_of(res):
    return [i["名稱"] for i in analyze_geju(res)["全盤"]]


# ---- 1. 六儀擊刑：獨立預期表（不引用引擎常數作預期）----
JIXING_EXPECT = {"戊": 3, "己": 2, "庚": 8, "辛": 9, "壬": 4, "癸": 4}
check("擊刑表與古籍一致", LIUYI_JIXING == JIXING_EXPECT)
for yi, gong in JIXING_EXPECT.items():
    b = make_board("甲子", "甲子", True, 1, "戊",
                   {g: "乙" for g in range(1, 10)},
                   {gong: [yi]}, {g: "休門" for g in range(1, 10)})
    check(f"擊刑 {yi}→宮{gong}", "擊刑" in items_of(b, str(gong)))
    # 同儀落其他宮不得報擊刑
    other = 1 if gong != 1 else 2
    b2 = make_board("甲子", "甲子", True, 1, "戊",
                    {g: "乙" for g in range(1, 10)},
                    {other: [yi]}, {g: "休門" for g in range(1, 10)})
    check(f"擊刑不漏 {yi}落宮{other}無刑", "擊刑" not in items_of(b2, str(other)))

# ---- 2. 暗干飛干：陽遁順／陰遁逆（手算基準）----
# 陽遁、值使落坤二、時干庚：宮2庚 3辛 4壬 5辛?→ k序：2庚 3辛 4壬 5癸 6丁 7丙 8乙 9戊 1己
b = make_board("甲子", "庚子", True, 2, "戊",
               {g: "乙" for g in range(1, 10)}, {}, {g: "休門" for g in range(1, 10)})
b["輸入"]["四柱"]["時柱"] = "庚辰"
g = analyze_geju(b)["逐宮"]
expect_yang = {"2": "庚", "3": "辛", "4": "壬", "5": "癸", "6": "丁",
               "7": "丙", "8": "乙", "9": "戊", "1": "己"}
for p, s in expect_yang.items():
    check(f"暗干陽遁 宮{p}={s}", g[p]["暗干"] == s, f"got {g[p]['暗干']}")
# 陰遁、值使落離九、時干乙：宮9乙 8戊 7己 6庚 5辛 4壬 3癸 2丁 1丙
b2 = make_board("甲子", "乙丑", False, 9, "戊",
                {g: "乙" for g in range(1, 10)}, {}, {g: "休門" for g in range(1, 10)})
g2 = analyze_geju(b2)["逐宮"]
expect_yin = {"9": "乙", "8": "戊", "7": "己", "6": "庚", "5": "辛",
              "4": "壬", "3": "癸", "2": "丁", "1": "丙"}
for p, s in expect_yin.items():
    check(f"暗干陰遁 宮{p}={s}", g2[p]["暗干"] == s, f"got {g2[p]['暗干']}")
# 九宮暗干恰為九干不重複
check("暗干九宮九干不重複", sorted(g[p]["暗干"] for p in "123456789") ==
      sorted(QILIU_ORDER))

# ---- 3. 門迫／門受制方向不混 ----
# 開門(金)落震三(木)：金克木＝門迫
b = make_board("甲子", "甲子", True, 1, "戊",
               {g: "乙" for g in range(1, 10)}, {},
               {**{g: "休門" for g in range(1, 10)}, 3: "開門"})
check("門迫 開門落震三", "門迫" in items_of(b, "3"))
# 開門(金)落離九(火)：火克金＝門受制（吉門受制標兇）
b = make_board("甲子", "甲子", True, 1, "戊",
               {g: "乙" for g in range(1, 10)}, {},
               {**{g: "休門" for g in range(1, 10)}, 9: "開門"})
res = analyze_geju(b)
it = [i for i in res["逐宮"]["9"]["格局"] if i["名稱"] == "門受制"]
check("門受制 開門落離九", bool(it) and it[0]["性質"] == "兇")
check("門受制不誤標門迫", "門迫" not in items_of(b, "9"))
# 死門(土)落震三(木)：宮克門、非吉門→性質中
b = make_board("甲子", "甲子", True, 1, "戊",
               {g: "乙" for g in range(1, 10)}, {},
               {**{g: "休門" for g in range(1, 10)}, 3: "死門"})
res = analyze_geju(b)
it = [i for i in res["逐宮"]["3"]["格局"] if i["名稱"] == "門受制"]
check("門受制 死門落震三性質中", bool(it) and it[0]["性質"] == "中")

# ---- 4. 五不遇時：十組全驗 ----
WUBUYU = {"甲": "庚", "乙": "辛", "丙": "壬", "丁": "癸", "戊": "甲",
          "己": "乙", "庚": "丙", "辛": "丁", "壬": "戊", "癸": "己"}
for dg, tg in WUBUYU.items():
    b = make_board(dg + "子", tg + "子", True, 1, "戊",
                   {g: "乙" for g in range(1, 10)}, {}, {g: "休門" for g in range(1, 10)})
    check(f"五不遇時 {dg}日{tg}時", "五不遇時" in names_of(b))
b = make_board("甲子", "乙丑", True, 1, "戊",
               {g: "乙" for g in range(1, 10)}, {}, {g: "休門" for g in range(1, 10)})
check("五不遇時不誤報 甲日乙時", "五不遇時" not in names_of(b))

# ---- 5. 時干入墓（兩傳本分標）----
for gz in ("丙戌", "戊戌", "壬辰", "丁丑", "癸未"):
    b = make_board("甲子", gz, True, 1, "戊",
                   {g: "乙" for g in range(1, 10)}, {}, {g: "休門" for g in range(1, 10)})
    res = analyze_geju(b)
    hit = [i for i in res["全盤"] if i["名稱"] == "時干入墓"]
    check(f"時干入墓 {gz}", bool(hit) and "煙波釣叟歌" in hit[0]["細節"])
for gz in ("乙未", "辛丑"):
    b = make_board("甲子", gz, True, 1, "戊",
                   {g: "乙" for g in range(1, 10)}, {}, {g: "休門" for g in range(1, 10)})
    res = analyze_geju(b)
    hit = [i for i in res["全盤"] if i["名稱"] == "時干入墓"]
    check(f"時干入墓 {gz}（統宗別注）", bool(hit) and "統宗" in hit[0]["細節"])

# ---- 6. 天盤干入墓與時干入墓分開 ----
b = make_board("甲子", "甲子", True, 1, "戊",
               {g: "乙" for g in range(1, 10)}, {6: ["丙"]},
               {g: "休門" for g in range(1, 10)})
check("天盤丙入墓乾六", "天盤干入墓" in items_of(b, "6"))
check("入墓不與時干入墓混", "時干入墓" not in names_of(b))
# 三奇入墓（乙坤丙乾丁艮）與五行墓庫獨立：丁落艮八＝三奇入墓、非五行墓庫
b = make_board("甲子", "甲子", True, 1, "戊",
               {g: "乙" for g in range(1, 10)}, {8: ["丁"]},
               {g: "休門" for g in range(1, 10)})
check("丁落艮八＝三奇入墓", "三奇入墓" in items_of(b, "8"))
check("丁落艮八非五行墓庫", "天盤干入墓" not in items_of(b, "8"))
# 丁落乾六＝五行墓庫、非三奇入墓
b = make_board("甲子", "甲子", True, 1, "戊",
               {g: "乙" for g in range(1, 10)}, {6: ["丁"]},
               {g: "休門" for g in range(1, 10)})
check("丁落乾六＝五行墓庫", "天盤干入墓" in items_of(b, "6"))
check("丁落乾六非三奇入墓", "三奇入墓" not in items_of(b, "6"))

# ---- 7. 伏吟／反吟（星與門獨立）----
# 伏吟盤：天盤干＝地盤干、門回本宮
earth_fy = {1: "戊", 2: "己", 3: "庚", 4: "辛", 5: "壬", 6: "癸", 7: "丁", 8: "丙", 9: "乙"}
doors_fy = {1: "休門", 2: "死門", 3: "傷門", 4: "杜門", 5: "", 6: "開門", 7: "驚門", 8: "生門", 9: "景門"}
b = make_board("甲子", "甲子", True, 1, "戊", earth_fy,
               {g: [earth_fy[g]] for g in range(1, 10)}, doors_fy)
nm = names_of(b)
check("伏吟判出", "伏吟" in nm and "門伏吟" in nm)
check("伏吟不誤報反吟", "反吟" not in nm and "門反吟" not in nm)
# 反吟盤：天盤干＝對沖宮地盤干
b = make_board("甲子", "甲子", True, 1, "戊", earth_fy,
               {g: [earth_fy[{1: 9, 9: 1, 2: 8, 8: 2, 3: 7, 7: 3, 4: 6, 6: 4, 5: 5}[g]]]
                for g in range(1, 10)}, doors_fy)
nm = names_of(b)
check("反吟判出", "反吟" in nm)
check("反吟不誤報伏吟", "伏吟" not in nm)
# 門反吟：門落對沖宮
doors_fan = {**doors_fy}
for a, bb in ((1, 9), (9, 1), (2, 8), (8, 2), (3, 7), (7, 3), (4, 6), (6, 4)):
    doors_fan[a] = doors_fy[bb]
b = make_board("甲子", "甲子", True, 1, "戊", earth_fy,
               {g: [earth_fy[g]] for g in range(1, 10)}, doors_fan)
nm = names_of(b)
check("門反吟判出", "門反吟" in nm)
check("門反吟不誤報門伏吟", "門伏吟" not in nm)

# ---- 8. 十干克應方向性 ----
b = make_board("甲子", "甲子", True, 1, "戊",
               {**{g: "乙" for g in range(1, 10)}, 2: "丙"},
               {2: ["戊"]}, {g: "休門" for g in range(1, 10)})
ke = analyze_geju(b)["逐宮"]["2"]["十干克應"][0]
check("戊加丙＝青龍返首", ke["格名"] == "青龍返首" and ke["性質"] == "吉")
b = make_board("甲子", "甲子", True, 1, "戊",
               {**{g: "乙" for g in range(1, 10)}, 2: "戊"},
               {2: ["丙"]}, {g: "休門" for g in range(1, 10)})
ke = analyze_geju(b)["逐宮"]["2"]["十干克應"][0]
check("丙加戊＝飛鳥跌穴（反向不同格）", ke["格名"] == "飛鳥跌穴")
check("81格表完整", len({(g, e) for g in QILIU_ORDER for e in QILIU_ORDER}) == 81)

# ---- 8b. GEJU_TEN_STEMS 資料表直驗：81 格全非空＋古籍格名抽點 ----
from qimen_spec_reference import GEJU_TEN_STEMS
check("GEJU表81格全非空", len(GEJU_TEN_STEMS) == 81 and all(v for v in GEJU_TEN_STEMS.values()))
GEJU_SPOT = {
    ("戊", "戊"): "伏吟", ("戊", "丙"): "青龍返首", ("丙", "戊"): "飛鳥跌穴",
    ("庚", "丙"): "太白入熒", ("丙", "庚"): "熒入太白", ("丁", "癸"): "朱雀投江",
    ("癸", "丁"): "螣蛇夭矯", ("乙", "辛"): "青龍逃走", ("辛", "乙"): "白虎猖狂",
    ("庚", "庚"): "太白同宮", ("己", "庚"): "刑格", ("庚", "己"): "刑格",
    ("庚", "癸"): "大格", ("辛", "丁"): "獄神得奇", ("丁", "戊"): "青龍轉光",
    ("乙", "丙"): "奇儀順生",
}
for (t, d), name in GEJU_SPOT.items():
    check(f"格名 {t}加{d}={name}", GEJU_TEN_STEMS.get((t, d)) == name,
          f"got {GEJU_TEN_STEMS.get((t, d))}")

# ---- 9. 三奇配吉門 ----
b = make_board("甲子", "甲子", True, 1, "戊",
               {g: "乙" for g in range(1, 10)}, {3: ["乙"]},
               {**{g: "休門" for g in range(1, 10)}, 3: "開門"})
check("乙+開門＝三奇配吉門", "三奇配吉門" in items_of(b, "3"))

# ---- 10. 端到端：真實排盤含格局欄位且自洽 ----
r = paipan(2026, 1, 1, 7, 13, 0, use_true_solar=False)
check("端到端 九宮皆含暗干/宮藏干/格局/克應",
      all(all(k in r["九宮"][g] for k in ("暗干", "宮藏干", "本宮格局", "十干克應"))
          for g in "123456789"))
check("端到端 頂層格局索引", all(k in r["格局"] for k in ("全盤", "門迫宮", "擊刑宮", "入墓宮", "暗干流派")))
# 擊刑宮索引與逐宮一致
for g in "123456789":
    in_idx = g in r["格局"]["擊刑宮"]
    has = any(i["名稱"] == "擊刑" for i in r["九宮"][g]["本宮格局"])
    check(f"端到端 擊刑索引一致 宮{g}", in_idx == has)

print(f"\n格局單元測試：通過 {PASS} / 失敗 {FAIL}")
sys.exit(1 if FAIL else 0)
