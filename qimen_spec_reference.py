#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
奇門遁甲排盤參考實作 — 依據《奇門遁甲排盤演算法規格書》(Spec)
排盤體系：時家轉盤奇門（拆補法）
寄宮規則：中五宮全年一律寄坤二宮
曆法依賴：lunar_python（精確天文節氣）
"""

from datetime import datetime
from lunar_python import Solar

# ======================== 靜態常數 (Spec 第 2 節) ========================

STEMS = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
BRANCHES = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]

QILIU_ORDER = ["戊", "己", "庚", "辛", "壬", "癸", "丁", "丙", "乙"]

RING_CLOCKWISE = [1, 8, 3, 4, 9, 2, 7, 6]  # 順時針宮數，跳過中5

BASE_STAR = {
    "1": "天蓬", "2": "天芮", "3": "天衝", "4": "天輔", "5": "天禱",
    "6": "天心", "7": "天柱", "8": "天任", "9": "天英"
}

BASE_DOOR = {
    "1": "休門", "2": "死門", "3": "傷門", "4": "杜門", "5": None,
    "6": "開門", "7": "驚門", "8": "生門", "9": "景門"
}

GODS = ["值符", "螣蛇", "太陰", "六合", "白虎", "玄武", "九地", "九天"]

# 六甲旬首與隱儀（地支索引 -> 隱儀）
# 甲子(0)→戊, 甲戌(10)→己, 甲申(8)→庚, 甲午(5)→辛, 甲辰(4)→壬, 甲寅(2)→癸
XUN_SHOU_MAP = {
    "0": "戊", "10": "己", "8": "庚", "5": "辛", "4": "壬", "2": "癸"
}

LIUJIA_XUN = {
    "甲子": ("戊", ["戌", "亥"]),
    "甲戌": ("己", ["申", "酉"]),
    "甲申": ("庚", ["午", "未"]),
    "甲午": ("辛", ["辰", "巳"]),
    "甲辰": ("壬", ["寅", "卯"]),
    "甲寅": ("癸", ["子", "丑"]),
}

SOLAR_TERM_JU = {
    "冬至": [1, 7, 4], "小寒": [2, 8, 5], "大寒": [3, 9, 6],
    "立春": [8, 5, 2], "雨水": [9, 6, 3], "驚蟄": [1, 7, 4],
    "春分": [3, 9, 6], "清明": [4, 1, 7], "穀雨": [5, 2, 8],
    "立夏": [4, 1, 7], "小滿": [5, 2, 8], "芒種": [6, 3, 9],
    "夏至": [9, 3, 6], "小暑": [8, 2, 5], "大暑": [7, 1, 4],
    "立秋": [2, 5, 8], "處暑": [1, 4, 7], "白露": [9, 3, 6],
    "秋分": [7, 1, 4], "寒露": [6, 9, 3], "霜降": [5, 8, 2],
    "立冬": [6, 9, 3], "小雪": [5, 8, 2], "大雪": [4, 7, 1]
}

YANG_DUN_TERMS = {
    "冬至", "小寒", "大寒", "立春", "雨水", "驚蟄",
    "春分", "清明", "穀雨", "立夏", "小滿", "芒種"
}

# 地支對應宮位
DIZHI_GONG = {"子": 1, "丑": 8, "寅": 3, "卯": 4, "辰": 4, "巳": 4,
              "午": 9, "未": 2, "申": 2, "酉": 7, "戌": 6, "亥": 6}

# 驛馬
YIMA_MAP = {
    "申": "寅", "子": "寅", "辰": "寅",
    "寅": "申", "午": "申", "戌": "申",
    "巳": "亥", "酉": "亥", "丑": "亥",
    "亥": "巳", "卯": "巳", "未": "巳",
}


# ======================== 工具函數 ========================

def ganzhi_index(gan: str, zhi: str) -> int:
    """六十甲子索引 (0~59)"""
    for i in range(60):
        if STEMS[i % 10] == gan and BRANCHES[i % 12] == zhi:
            return i
    raise ValueError(f"無效干支: {gan}{zhi}")


def solar_to_datetime(solar) -> datetime:
    """lunar_python Solar 物件轉 datetime"""
    return datetime(
        solar.getYear(), solar.getMonth(), solar.getDay(),
        solar.getHour(), solar.getMinute(), solar.getSecond()
    )


def get_current_solar_term(dt: datetime, jq_table: dict) -> str:
    """取得 dt 所處的最近已交接節氣名稱"""
    current_name = None
    current_time = None
    for name, solar in jq_table.items():
        t = solar_to_datetime(solar)
        if dt >= t:
            if current_time is None or t > current_time:
                current_time = t
                current_name = name
    return current_name


# ======================== 核心排盤 ========================

def paipan(year: int, month: int, day: int,
           hour: int, minute: int = 0, second: int = 0) -> dict:
    """
    奇門遁甲排盤主函數 (依據 Spec)
    """
    dt = datetime(year, month, day, hour, minute, second)

    # ---- Step 1：四柱與節氣 ----
    solar = Solar.fromYmdHms(year, month, day, hour, minute, second)
    lunar = solar.getLunar()
    bazi = lunar.getBaZi()  # [年柱, 月柱, 日柱, 時柱]

    year_ganzhi = bazi[0]
    month_ganzhi = bazi[1]
    day_ganzhi = bazi[2]
    time_ganzhi = bazi[3]

    day_gan, day_zhi = day_ganzhi[0], day_ganzhi[1]
    time_gan, time_zhi = time_ganzhi[0], time_ganzhi[1]

    # 日干支索引 (0~59)
    day_idx = ganzhi_index(day_gan, day_zhi)

    # 節氣表與當前節氣
    jq_table = lunar.getJieQiTable()
    current_solar_term = get_current_solar_term(dt, jq_table)

    # ---- Step 2：定陰陽遁與局數 (拆補法) ----
    is_yang = current_solar_term in YANG_DUN_TERMS

    # 三元簡化公式：yuan_idx = (day_ganzhi_idx // 5) % 3
    yuan_idx = (day_idx // 5) % 3

    ju_number = SOLAR_TERM_JU[current_solar_term][yuan_idx]

    # ---- Step 3：布地盤 ----
    earth_plate = {}  # palace -> stem
    for i in range(9):
        if is_yang:
            palace = (ju_number - 1 + i) % 9 + 1
        else:
            palace = (ju_number - 1 - i + 9) % 9 + 1
        earth_plate[palace] = QILIU_ORDER[i]

    earth_stem_to_palace = {v: k for k, v in earth_plate.items()}

    # ---- Step 4：定旬首、值符星、值使門 ----
    # 旬首（使用 lunar_python 內建，避免手動計算錯誤）
    xun_name = lunar.getDayXun()  # 如 "甲子"
    xun_stem_hidden = LIUJIA_XUN[xun_name][0]  # 隱儀
    xun_zhi = xun_name[1]  # 旬首地支
    xun_zhi_idx = BRANCHES.index(xun_zhi)

    # 旬首落宮（地盤中哪個宮位有該隱儀天干）
    origin_palace = earth_stem_to_palace[xun_stem_hidden]

    # 值符星
    if origin_palace == 5:
        zhi_fu_star = "天禱"
    else:
        zhi_fu_star = BASE_STAR[str(origin_palace)]

    # 寄宮處理
    effective_origin = 2 if origin_palace == 5 else origin_palace

    # 值使門
    if effective_origin == 5:
        zhi_shi_door = "死門"  # 借坤二宮
    else:
        zhi_shi_door = BASE_DOOR[str(effective_origin)]

    # ---- Step 5：轉天盤與九星 ----
    # 時干落宮
    if time_gan == "甲":
        effective_h_stem = xun_stem_hidden
    else:
        effective_h_stem = time_gan

    raw_target = earth_stem_to_palace[effective_h_stem]
    target_palace = 2 if raw_target == 5 else raw_target

    # 計算星移偏移量
    ring = RING_CLOCKWISE
    idx_start = ring.index(effective_origin)
    idx_end = ring.index(target_palace)
    star_shift = (idx_end - idx_start + 8) % 8

    # 旋轉九星與天盤奇儀
    heaven_stars = {p: [] for p in range(1, 10)}
    heaven_stems = {p: [] for p in range(1, 10)}

    for k in range(8):
        old_p = ring[k]
        new_p = ring[(k + star_shift) % 8]
        heaven_stars[new_p].append(BASE_STAR[str(old_p)])
        heaven_stems[new_p].append(earth_plate[old_p])
        # 中五宮綁定：若 old_p == 2 (坤宮，原天芮)，把天禱與 earth_plate[5] 附加到 new_p
        if old_p == 2:
            heaven_stars[new_p].append("天禱")
            heaven_stems[new_p].append(earth_plate.get(5, ""))

    # 中五宮本身
    heaven_stars[5] = ["天禱"]
    heaven_stems[5] = [earth_plate.get(5, "")]

    # ---- Step 6：飛轉八門 ----
    # 從 origin_palace (未寄宮) 出發，依 h_stem 步移動
    h_stem_val = STEMS.index(time_gan)  # 0~9
    if is_yang:
        raw_door_target = (origin_palace - 1 + h_stem_val) % 9 + 1
    else:
        raw_door_target = (origin_palace - 1 - h_stem_val + 18) % 9 + 1
    door_target = 2 if raw_door_target == 5 else raw_door_target

    # 外圈旋轉八門
    d_start = ring.index(effective_origin)
    d_end = ring.index(door_target)
    door_shift = (d_end - d_start + 8) % 8

    doors = {}
    for k in range(8):
        old_p = ring[k]
        new_p = ring[(k + door_shift) % 8]
        doors[new_p] = BASE_DOOR[str(old_p)]

    # ---- Step 7：布八神 ----
    g_start = ring.index(target_palace)
    gods = {}
    for k in range(8):
        if is_yang:
            p = ring[(g_start + k) % 8]
        else:
            p = ring[(g_start - k + 8) % 8]
        gods[p] = GODS[k]

    # ---- 輔助：空亡、驛馬 ----
    day_xun_kong = lunar.getDayXunKong()  # 如 "戌亥"
    kong_zhi = list(day_xun_kong) if day_xun_kong else []
    kong_gong = [DIZHI_GONG[z] for z in kong_zhi if z in DIZHI_GONG]

    yima_zhi = YIMA_MAP.get(time_zhi, "")
    yima_gong = DIZHI_GONG.get(yima_zhi, 0)

    # ---- 組裝結果 ----
    result = {
        "輸入": {
            "公曆": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "四柱": {
                "年柱": year_ganzhi,
                "月柱": month_ganzhi,
                "日柱": day_ganzhi,
                "時柱": time_ganzhi
            }
        },
        "節氣": current_solar_term,
        "陰陽遁": "陽遁" if is_yang else "陰遁",
        "三元": ["上元", "中元", "下元"][yuan_idx],
        "局數": ju_number,
        "旬首": xun_name,
        "隱儀": xun_stem_hidden,
        "值符星": zhi_fu_star,
        "值符原宮": origin_palace,
        "值符有效宮": effective_origin,
        "值使門": zhi_shi_door,
        "空亡地支": kong_zhi,
        "空亡宮位": kong_gong,
        "驛馬地支": yima_zhi,
        "驛馬宮位": yima_gong,
        "九宫": {}
    }

    GONG_NAME = {1: "坎一宮", 2: "坤二宮", 3: "震三宮", 4: "巽四宮",
                 5: "中五宮", 6: "乾六宮", 7: "兌七宮", 8: "艮八宮", 9: "離九宮"}
    GONG_FANGWEI = {1: "北", 2: "西南", 3: "東", 4: "東南", 5: "中",
                    6: "西北", 7: "西", 8: "東北", 9: "南"}
    GONG_WUXING = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土",
                   6: "金", 7: "金", 8: "土", 9: "火"}

    for gong in range(1, 10):
        if gong == 5:
            result["九宫"][str(gong)] = {
                "宮名": GONG_NAME[5],
                "方位": GONG_FANGWEI[5],
                "五行": GONG_WUXING[5],
                "地盤干": earth_plate.get(gong, ""),
                "天盤干": heaven_stems.get(gong, []),
                "九星": heaven_stars.get(gong, []),
                "八門": doors.get(gong, ""),
                "八神": gods.get(gong, ""),
                "空亡": gong in kong_gong,
                "備註": "天禱寄坤二宮"
            }
            continue
        result["九宫"][str(gong)] = {
            "宮名": GONG_NAME[gong],
            "方位": GONG_FANGWEI[gong],
            "五行": GONG_WUXING[gong],
            "地盤干": earth_plate.get(gong, ""),
            "天盤干": heaven_stems.get(gong, []),
            "九星": heaven_stars.get(gong, []),
            "八門": doors.get(gong, ""),
            "八神": gods.get(gong, ""),
            "空亡": gong in kong_gong
        }

    return result


if __name__ == "__main__":
    import json
    # 驗收測試 1：中五宮寄宮測試（2026-12-18 14:40 新北新店）
    print("=== 測試 1：2026-12-18 14:40 (丙寅日 乙未時) ===")
    r1 = paipan(2026, 12, 18, 14, 40, 0)
    print(json.dumps(r1, ensure_ascii=False, indent=2)[:2000])
    print("\n...")
