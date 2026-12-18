#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
奇門遁甲排盤參考實作 — 依據《奇門遁甲排盤演算法規格書》(Spec)
排盤體系：時家轉盤奇門（拆補法）
寄宮規則：中五宮全年一律寄坤二宮
曆法依賴：lunar_python（精確天文節氣）
時區：UTC+8（預設）
晚子時：23:00 起使用次日日柱（時柱仍按子時）
真太陽時：含經度修正及均時差
"""

from datetime import datetime, timedelta, timezone
from math import sin, cos, radians, floor
from lunar_python import Solar

ENGINE_VERSION = "1.0.0"
ENGINE_SCHOOL = "時家轉盤奇門（拆補法）"
DEFAULT_TZ = timezone(timedelta(hours=8))  # UTC+8
DEFAULT_LONGITUDE = 121.5  # 台北經度，供真太陽時修正
STANDARD_LONGITUDE = 120.0  # UTC+8 標準經度

# ======================== 靜態常數 (Spec 第 2 節) ========================

STEMS = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
BRANCHES = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]

QILIU_ORDER = ["戊", "己", "庚", "辛", "壬", "癸", "丁", "丙", "乙"]

RING_CLOCKWISE = [1, 8, 3, 4, 9, 2, 7, 6]  # 順時針宮數，跳過中5

BASE_STAR = {
    "1": "天蓬", "2": "天芮", "3": "天衝", "4": "天輔", "5": "天禽",
    "6": "天心", "7": "天柱", "8": "天任", "9": "天英"
}

BASE_DOOR = {
    "1": "休門", "2": "死門", "3": "傷門", "4": "杜門", "5": None,
    "6": "開門", "7": "驚門", "8": "生門", "9": "景門"
}

GODS_YANG = ["值符", "螣蛇", "太陰", "六合", "白虎", "玄武", "九地", "九天"]
GODS_YIN = ["值符", "螣蛇", "太陰", "六合", "勾陳", "朱雀", "九地", "九天"]

# 六甲旬首與隱儀（旬首名稱 -> (隱儀天干, 旬空地支列表)）
# 甲子(0)→戊/戌亥, 甲戌(10)→己/申酉, 甲申(8)→庚/午未,
# 甲午(6)→辛/辰巳, 甲辰(4)→壬/寅卯, 甲寅(2)→癸/子丑
LIUJIA_XUN = {
    "甲子": ("戊", ["戌", "亥"]),
    "甲戌": ("己", ["申", "酉"]),
    "甲申": ("庚", ["午", "未"]),
    "甲午": ("辛", ["辰", "巳"]),
    "甲辰": ("壬", ["寅", "卯"]),
    "甲寅": ("癸", ["子", "丑"]),
}

# XUN_SHOU_MAP：地支索引 -> 隱儀（供回溯相容）
# 甲子(0)→戊, 甲戌(10)→己, 甲申(8)→庚, 甲午(6)→辛, 甲辰(4)→壬, 甲寅(2)→癸
XUN_SHOU_MAP = {
    "0": "戊", "10": "己", "8": "庚", "6": "辛", "4": "壬", "2": "癸"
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

# 地支對應宮位（寅→艮八宮、卯→震三宮、辰巳→巽四宮、未申→乾六宮、戌亥→艮八宮？）
# 十二地支歸八宮：子1 丑8 寅8 卯3 辰4 巳4 午9 未2 申2 酉7 戌6 亥6
DIZHI_GONG = {
    "子": 1, "丑": 8, "寅": 8, "卯": 3,
    "辰": 4, "巳": 4, "午": 9, "未": 2,
    "申": 2, "酉": 7, "戌": 6, "亥": 6,
}

# 驛馬（四季馬：申子辰→寅，寅午戌→申，巳酉丑→亥，亥卯未→巳）
YIMA_MAP = {
    "申": "寅", "子": "寅", "辰": "寅",
    "寅": "申", "午": "申", "戌": "申",
    "巳": "亥", "酉": "亥", "丑": "亥",
    "亥": "巳", "卯": "巳", "未": "巳",
}

# ======================== 節氣名稱正規化 ========================

# lunar_python 可能回傳簡體、繁體或英文別名，全部正規化為繁體中文標準名
SOLAR_TERM_ALIASES = {
    # 英文別名 -> 繁體
    "DONG_ZHI": "冬至", "XIAO_HAN": "小寒", "DA_HAN": "大寒",
    "LI_CHUN": "立春", "YU_SHUI": "雨水", "JING_ZHE": "驚蟄",
    "LI_CHUN_2": "立春",
    "CHUN_FEN": "春分", "QING_MING": "清明", "GU_YU": "穀雨",
    "LI_XIA": "立夏", "XIAO_MAN": "小滿", "MANG_ZHONG": "芒種",
    "XIA_ZHI": "夏至", "XIAO_SHU": "小暑", "DA_SHU": "大暑",
    "LI_QIU": "立秋", "CHU_SHU": "處暑", "BAI_LU": "白露",
    "QIU_FEN": "秋分", "HAN_LU": "寒露", "SHUANG_JIANG": "霜降",
    "LI_DONG": "立冬", "XIAO_XUE": "小雪", "DA_XUE": "大雪",
    # 簡體中文 -> 繁體中文
    "惊蛰": "驚蟄", "谷雨": "穀雨", "小满": "小滿",
    "芒种": "芒種", "处暑": "處暑", "立春": "立春",
    "雨水": "雨水", "春分": "春分", "清明": "清明",
    "立夏": "立夏", "小暑": "小暑", "大暑": "大暑",
    "立秋": "立秋", "白露": "白露", "秋分": "秋分",
    "寒露": "寒露", "霜降": "霜降", "立冬": "立冬",
    "小雪": "小雪", "大雪": "大雪", "冬至": "冬至",
    "小寒": "小寒", "大寒": "大寒",
}


def normalize_solar_term(name: str) -> str:
    """將節氣名稱正規化為繁體中文標準名。

    支援 lunar_python 的簡體中文、繁體中文及英文別名（如 DONG_ZHI）。
    先正規化名稱，再依精確交節時間選擇最近已交接的節氣。
    """
    if name in SOLAR_TERM_ALIASES:
        return SOLAR_TERM_ALIASES[name]
    # 兜底：若已是繁體標準名則直接回傳
    if name in SOLAR_TERM_JU:
        return name
    return name


# ======================== 真太陽時（經度修正 + 均時差） ========================

def _equation_of_time(minute_of_year: int) -> float:
    """均時差（分鐘），近似公式。

    minute_of_year: 一年中的第幾分鐘（1-based）。
    回傳：均時差分鐘數（正表示真太陽時慢於平太陽時）。
    """
    B = radians(360.0 * (minute_of_year - 81) / 365.0)
    # 經典近似：EOT = 9.87*sin(2B) - 7.53*cos(B) - 1.5*sin(B)
    eot = 9.87 * sin(2 * B) - 7.53 * cos(B) - 1.5 * sin(B)
    return eot


def true_solar_offset_minutes(dt: datetime, longitude: float = DEFAULT_LONGITUDE,
                              standard_longitude: float = STANDARD_LONGITUDE) -> int:
    """計算真太陽時相對於標準時（UTC+8）的偏移分鐘數。

    公式：真太陽時 = 標準時 + (經度 - 標準經度) * 4 分鐘/度 + 均時差
    回傳整數分鐘（四捨五入）。
    """
    # 一年中的第幾天
    n = dt.timetuple().tm_yday
    # 一年中的第幾分鐘（近似，以當日 00:00 為基準加上當日分鐘）
    minute_of_year = (n - 1) * 1440 + dt.hour * 60 + dt.minute
    # 經度修正（分鐘）：每度 4 分鐘
    lon_offset = (longitude - standard_longitude) * 4.0
    # 均時差（分鐘）
    eot = _equation_of_time(minute_of_year)
    offset = lon_offset + eot
    return round(offset)


def apply_true_solar_time(dt: datetime, longitude: float = DEFAULT_LONGITUDE,
                          standard_longitude: float = STANDARD_LONGITUDE) -> datetime:
    """將標準時轉為真太陽時 datetime。"""
    offset = true_solar_offset_minutes(dt, longitude, standard_longitude)
    return dt + timedelta(minutes=offset)


# ======================== 工具函數 ========================

def ganzhi_index(gan: str, zhi: str) -> int:
    """六十甲子索引 (0~59)"""
    for i in range(60):
        if STEMS[i % 10] == gan and BRANCHES[i % 12] == zhi:
            return i
    raise ValueError(f"無效干支: {gan}{zhi}")


def solar_to_datetime(solar) -> datetime:
    """lunar_python Solar 物件轉 naive datetime（UTC+8 當地時間）。"""
    return datetime(
        solar.getYear(), solar.getMonth(), solar.getDay(),
        solar.getHour(), solar.getMinute(), solar.getSecond()
    )


def get_current_solar_term(dt: datetime, jq_table: dict) -> tuple:
    """取得 dt 所處的最近已交接節氣 (名稱, 精確交節 datetime)。

    先正規化 jq_table 鍵名，再依精確交節時間選擇最近已交接的節氣。
    不直接忽略英文別名，避免跨年節氣判斷錯誤。
    回傳 (term_name, term_datetime)。
    """
    current_name = None
    current_time = None
    for raw_name, solar in jq_table.items():
        name = normalize_solar_term(raw_name)
        if name not in SOLAR_TERM_JU:
            continue
        t = solar_to_datetime(solar)
        if dt >= t:
            if current_time is None or t > current_time:
                current_time = t
                current_name = name
    if current_name is None:
        raise ValueError("未找到已交接的節氣")
    return current_name, current_time


# ======================== 晚子時換日 ========================

def adjust_for_zi_wu(dt: datetime) -> tuple:
    """晚子時換日調整。

    23:00 起使用次日日柱（日柱、三元、符頭採次日），時柱仍按子時（丑時之前仍為子時）。
    回傳 (adjusted_dt, is_late_zi)。
    """
    if dt.hour >= 23:
        # 晚子時：日柱換為次日，時柱仍按子時
        next_day = dt + timedelta(days=1)
        adjusted = datetime(next_day.year, next_day.month, next_day.day,
                            0, 0, 0)  # 子時歸零，時柱由外部按子時計算
        return adjusted, True
    return dt, False


# ======================== 核心排盤 ========================

def paipan(year: int, month: int, day: int,
           hour: int, minute: int = 0, second: int = 0,
           longitude: float = DEFAULT_LONGITUDE,
           use_true_solar: bool = True) -> dict:
    """
    奇門遁甲排盤主函數 (依據 Spec)

    輸入：標準公曆時間（UTC+8）
    輸出：結構化 JSON 字典，含完整排盤資訊
    """
    # ---- 預設時區：UTC+8 ----
    tz = DEFAULT_TZ

    # ---- 晚子時換日（在四柱解析前調整日柱口徑）----
    dt_input = datetime(year, month, day, hour, minute, second)
    dt_lunar, is_late_zi = adjust_for_zi_wu(dt_input)

    # ---- Step 1：四柱與節氣（使用調整後的日柱口徑）----
    # 真太陽時：先轉為真太陽時，再解析四柱與節氣
    dt_ts = apply_true_solar_time(dt_lunar, longitude, STANDARD_LONGITUDE) if use_true_solar else dt_lunar

    solar = Solar.fromYmdHms(dt_ts.year, dt_ts.month, dt_ts.day,
                             dt_ts.hour, dt_ts.minute, dt_ts.second)
    lunar = solar.getLunar()
    bazi = lunar.getBaZi()  # [年柱, 月柱, 日柱, 時柱]

    year_ganzhi = bazi[0]
    month_ganzhi = bazi[1]
    day_ganzhi = bazi[2]
    time_ganzhi = bazi[3]

    day_gan, day_zhi = day_ganzhi[0], day_ganzhi[1]
    time_gan, time_zhi = time_ganzhi[0], time_ganzhi[1]

    # 日干支索引（三元、符頭採用調整後日柱）
    day_idx = ganzhi_index(day_gan, day_zhi)
    # 時干支索引
    time_idx = ganzhi_index(time_gan, time_zhi)

    # 節氣表與當前節氣（依真太陽時交節時間比較）
    jq_table = lunar.getJieQiTable()
    current_solar_term, current_term_dt = get_current_solar_term(dt_ts, jq_table)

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
    # 時家奇門用時柱旬首
    xun_name = lunar.getTimeXun()  # 如 "甲午"
    xun_stem_hidden = LIUJIA_XUN[xun_name][0]  # 隱儀
    xun_zhi = xun_name[1]  # 旬首地支

    # 時柱旬空
    time_xun_kong = lunar.getTimeXunKong()  # 如 "辰巳"
    kong_zhi = list(time_xun_kong) if time_xun_kong else []
    kong_gong = [DIZHI_GONG[z] for z in kong_zhi if z in DIZHI_GONG]

    # 旬首落宮（地盤中哪個宮位有該隱儀天干）＝ 值符原宮
    origin_palace = earth_stem_to_palace[xun_stem_hidden]

    # 值符星
    if origin_palace == 5:
        zhi_fu_star = "天禽"
    else:
        zhi_fu_star = BASE_STAR[str(origin_palace)]

    # 寄宮處理：中五宮寄坤二宮
    zhi_fu_effective_palace = 2 if origin_palace == 5 else origin_palace

    # 值使門
    if zhi_fu_effective_palace == 5:
        zhi_shi_door = "死門"  # 借坤二宮
    else:
        zhi_shi_door = BASE_DOOR[str(zhi_fu_effective_palace)]
    zhi_shi_original_palace = zhi_fu_effective_palace  # 值使原宮＝值符有效宮（拆補法）
    zhi_shi_effective_palace = zhi_fu_effective_palace

    # ---- Step 5：轉天盤與九星 ----
    # 時干落宮
    if time_gan == "甲":
        effective_h_stem = xun_stem_hidden
    else:
        effective_h_stem = time_gan

    raw_target = earth_stem_to_palace[effective_h_stem]
    target_palace = 2 if raw_target == 5 else raw_target  # 時干落宮（中五寄坤）

    # 計算星移偏移量（從值符有效宮到時干落宮）
    ring = RING_CLOCKWISE
    idx_start = ring.index(zhi_fu_effective_palace)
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
        # 天禽隨天芮同步轉動：old_p == 2 (坤宮，原天芮) 時，把天禽與中五宮地盤干附加到 new_p
        if old_p == 2:
            heaven_stars[new_p].append("天禽")
            heaven_stems[new_p].append(earth_plate[5])

    # 中五宮僅保留地盤資訊，不得重複配置天盤星與天盤干
    heaven_stars[5] = []
    heaven_stems[5] = []

    # ---- Step 6：飛轉八門 ----
    # 從值符原宮 (未寄宮) 出發，依 h_stem 步移動
    h_stem_val = STEMS.index(time_gan)  # 0~9
    if is_yang:
        raw_door_target = (origin_palace - 1 + h_stem_val) % 9 + 1
    else:
        raw_door_target = (origin_palace - 1 - h_stem_val + 18) % 9 + 1
    door_target = 2 if raw_door_target == 5 else raw_door_target

    # 外圈旋轉八門（從值符有效宮到值使最終落宮）
    d_start = ring.index(zhi_fu_effective_palace)
    d_end = ring.index(door_target)
    door_shift = (d_end - d_start + 8) % 8

    doors = {}
    for k in range(8):
        old_p = ring[k]
        new_p = ring[(k + door_shift) % 8]
        doors[new_p] = BASE_DOOR[str(old_p)]

    # ---- Step 7：布八神 ----
    g_start = ring.index(target_palace)
    gods = GODS_YANG if is_yang else GODS_YIN
    gods_map = {}
    for k in range(8):
        if is_yang:
            p = ring[(g_start + k) % 8]
        else:
            p = ring[(g_start - k + 8) % 8]
        gods_map[p] = gods[k]

    # ---- 驛馬（以時支為準）----
    yima_zhi = YIMA_MAP.get(time_zhi, "")
    yima_gong = DIZHI_GONG.get(yima_zhi, 0)

    # ---- 組裝結果 ----
    result = {
        "engine": {
            "version": ENGINE_VERSION,
            "school": ENGINE_SCHOOL,
            "timezone": "UTC+8",
            "longitude": longitude,
            "use_true_solar_time": use_true_solar,
            "late_zi_hour": is_late_zi,
        },
        "輸入": {
            "公曆": dt_input.strftime("%Y-%m-%d %H:%M:%S"),
            "公曆_真太陽時": dt_ts.strftime("%Y-%m-%d %H:%M:%S"),
            "四柱": {
                "年柱": year_ganzhi,
                "月柱": month_ganzhi,
                "日柱": day_ganzhi,
                "時柱": time_ganzhi
            },
            "日干支索引": day_idx,
            "時干支索引": time_idx,
        },
        "節氣": {
            "名稱": current_solar_term,
            "精確交節時間": current_term_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "陰陽遁": "陽遁" if is_yang else "陰遁",
        },
        "三元": ["上元", "中元", "下元"][yuan_idx],
        "局數": ju_number,
        "時旬首": xun_name,
        "隱儀": xun_stem_hidden,
        "時旬空": {
            "地支": kong_zhi,
            "宮位": kong_gong,
        },
        "驛馬": {
            "地支": yima_zhi,
            "宮位": yima_gong,
        },
        "值符": {
            "星": zhi_fu_star,
            "原宮": origin_palace,
            "寄宮": zhi_fu_effective_palace,
            "最終落宮": zhi_fu_effective_palace,
        },
        "值使": {
            "門": zhi_shi_door,
            "原宮": zhi_shi_original_palace,
            "寄宮": zhi_shi_effective_palace,
            "最終落宮": zhi_shi_effective_palace,
        },
        "九宫": {},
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
                "天盤干": [],  # 中五宮不配置天盤干
                "九星": [],  # 中五宮不配置天盤星
                "八門": doors.get(gong, ""),
                "八神": gods_map.get(gong, ""),
                "空亡": gong in kong_gong,
                "備註": "天禽寄坤二宮（中五宮僅保留地盤資訊）"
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
            "八神": gods_map.get(gong, ""),
            "空亡": gong in kong_gong
        }

    return result


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) >= 4:
        year = int(sys.argv[1])
        month = int(sys.argv[2])
        day = int(sys.argv[3])
        hour = int(sys.argv[4]) if len(sys.argv) >= 5 else 0
        minute = int(sys.argv[5]) if len(sys.argv) >= 6 else 0
        second = int(sys.argv[6]) if len(sys.argv) >= 7 else 0
    else:
        now = datetime.now()
        year, month, day = now.year, now.month, now.day
        hour, minute, second = now.hour, now.minute, now.second

    r = paipan(year, month, day, hour, minute, second)
    print(json.dumps(r, ensure_ascii=False, indent=2))
