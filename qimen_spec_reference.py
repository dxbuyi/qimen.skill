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

ENGINE_VERSION = "1.2.1"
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


# ======================== 格局判斷常數（十干克應 81 格名以《奇門旨歸》卷五為底本） ========================

GONG_WUXING = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土",
               6: "金", 7: "金", 8: "土", 9: "火"}

GAN_WUXING = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
              "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}

WUXING_SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
WUXING_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

DOOR_WUXING = {"休門": "水", "生門": "土", "傷門": "木", "杜門": "木",
               "景門": "火", "死門": "土", "驚門": "金", "開門": "金"}

# 十二地支宮位所藏地支（子1 丑寅8 卯3 辰巳4 午9 未申2 酉7 戌亥6）
GONG_BRANCHES = {1: ["子"], 2: ["未", "申"], 3: ["卯"], 4: ["辰", "巳"],
                 5: [], 6: ["戌", "亥"], 7: ["酉"], 8: ["丑", "寅"], 9: ["午"]}

# 六儀擊刑固定宮（甲子戊擊震三、甲戌己擊坤二、甲申庚擊艮八、
# 甲午辛擊離九、甲辰壬擊巽四、甲寅癸擊巽四）
LIUYI_JIXING = {"戊": 3, "己": 2, "庚": 8, "辛": 9, "壬": 4, "癸": 4}

# 地支藏干
BRANCH_HIDDEN = {
    "子": ["癸"], "丑": ["己", "癸", "辛"], "寅": ["甲", "丙", "戊"],
    "卯": ["乙"], "辰": ["戊", "乙", "癸"], "巳": ["丙", "庚", "戊"],
    "午": ["丁", "己"], "未": ["己", "丁", "乙"], "申": ["庚", "壬", "戊"],
    "酉": ["辛"], "戌": ["戊", "辛", "丁"], "亥": ["壬", "甲"],
}

OPPOSITE_GONG = {1: 9, 9: 1, 2: 8, 8: 2, 3: 7, 7: 3, 4: 6, 6: 4}

# 陽干五行入墓宮（火墓戌→乾六、木墓未→坤二、金墓丑→艮八、水墓辰→巽四）
STEM_TOMB_GONG = {"丙": 6, "丁": 6, "甲": 2, "乙": 2,
                  "庚": 8, "辛": 8, "壬": 4, "癸": 4}

# 三奇入墓（奇門古籍主流單干墓：乙墓未坤二、丙墓戌乾六、丁墓丑艮八，陰生陰死派）
# 與上方五行墓庫（陽生陽死，丁墓戌）為不同判斷，兩並存、各自標名
SANQI_TOMB_GONG = {"乙": 2, "丙": 6, "丁": 8}

# 五不遇時：剋日干之同氣干加臨時干
WU_BU_YU_SHI = {"甲": "庚", "乙": "辛", "丙": "壬", "丁": "癸", "戊": "甲",
                "己": "乙", "庚": "丙", "辛": "丁", "壬": "戊", "癸": "己"}

# 時干入墓（《煙波釣叟歌》；乙未、辛丑僅見《奇門遁甲統宗》）
RU_MU_HOURS = {"丙戌", "戊戌", "壬辰", "丁丑", "癸未"}
RU_MU_HOURS_TONGZONG = {"乙未", "辛丑"}

# 十干克應 81 格（天盤干×地盤干；地盤干序：戊己庚辛壬癸丁丙乙）
_QILIU = ["戊", "己", "庚", "辛", "壬", "癸", "丁", "丙", "乙"]
_GEJU_RAW = {
    "戊": "伏吟|貴人入獄|值符飛宮|青龍折足|龍入天牢|青龍華蓋|青龍耀明|青龍返首|青龍合靈",
    "己": "犬遇青龍|地戶逢鬼|刑格|遊魂入墓|地網高張|地刑元武|朱雀入墓|火孛地戶|墓神不明",
    "庚": "天乙伏宮|刑格|太白同宮|白虎干格|小格|大格|亭亭之格|太白入熒|太白蓬星",
    "辛": "困龍被傷|入獄自刑|白虎出力|伏吟天庭|兇蛇入獄|天牢華蓋|獄神得奇|干合孛師|白虎猖狂",
    "壬": "蛇化龍|兇蛇入獄|太白擒蛇|螣蛇相纏|蛇入地羅|幼女奸淫|干合蛇刑|水蛇入火|小蛇",
    "癸": "天乙會合|華蓋地戶|太白入網|網蓋天牢|復見螣蛇|天網四張|螣蛇夭矯|華蓋孛師|華蓋蓬星",
    "丁": "青龍轉光|火入勾陳|年月日時格|朱雀入獄|五神互合|朱雀投江|奇入太陰|星隨月轉|人遁吉格",
    "丙": "飛鳥跌穴|火孛入刑|熒入太白|謀事成就|火入天羅|華蓋孛師|星奇朱雀|月奇孛師|日月並行",
    "乙": "利陰害陽|日奇入霧|日奇被刑|青龍逃走|日奇入地|華蓋青龍|奇儀相佐|奇儀順生|日奇伏吟",
}
GEJU_TEN_STEMS = {(g, e): n for g, raw in _GEJU_RAW.items()
                  for e, n in zip(_QILIU, raw.split("|"))}

# 格名性質（僅標古籍明確者；未標者須合門星宮旺衰另斷）
GEJU_NATURE = {
    "青龍返首": "吉", "飛鳥跌穴": "吉", "人遁吉格": "吉", "奇儀順生": "吉",
    "青龍耀明": "吉", "五神互合": "吉", "謀事成就": "吉",
    "太白入熒": "兇", "熒入太白": "兇", "朱雀投江": "兇", "螣蛇夭矯": "兇",
    "天網四張": "兇", "青龍逃走": "兇", "白虎猖狂": "兇", "刑格": "兇",
    "太白同宮": "兇", "白虎干格": "兇", "大格": "兇", "小格": "兇",
    "太白入網": "兇", "伏吟": "兇",
}

# 三奇配吉門（乙丙丁配開休生）
SANQI_DOOR = {("乙", "開門"), ("丙", "休門"), ("丁", "生門")}


def analyze_geju(result: dict) -> dict:
    """時家奇門格局判斷：伏吟反吟、門迫門受制、五不遇時、時干入墓、
    六甲擊刑、天盤干入墓、三奇配吉門、十干克應、宮藏干（暗干）。"""
    palaces = result["九宮"]
    gz = result["輸入"]["四柱"]
    day_gan, time_gan = gz["日柱"][0], gz["時柱"][0]
    time_ganzhi = gz["時柱"]
    hidden_yi = result["隱儀"]
    board_patterns = []

    # ---- 全盤伏吟／反吟（星與門各自判斷）----
    star_fuyin = star_fanyin = door_fuyin = door_fanyin = True
    for g in "123456789":
        if g == "5":
            continue
        p = palaces[g]
        gong = int(g)
        opp = str(OPPOSITE_GONG[gong])
        if p["地盤干"] not in p["天盤干"]:
            star_fuyin = False
        if palaces[opp]["地盤干"] not in p["天盤干"]:
            star_fanyin = False
        if p["八門"] != BASE_DOOR[g]:
            door_fuyin = False
        if p["八門"] != BASE_DOOR[opp]:
            door_fanyin = False
    if star_fuyin:
        board_patterns.append({"名稱": "伏吟", "性質": "兇",
                               "細節": "九星回本宮（天地盤干相同），宜守不宜動"})
    if star_fanyin:
        board_patterns.append({"名稱": "反吟", "性質": "兇",
                               "細節": "九星盡落對沖宮，事情反覆"})
    if door_fuyin:
        board_patterns.append({"名稱": "門伏吟", "性質": "兇",
                               "細節": "八門回本宮"})
    if door_fanyin:
        board_patterns.append({"名稱": "門反吟", "性質": "兇",
                               "細節": "八門盡落對沖宮"})

    # ---- 五不遇時 ----
    if WU_BU_YU_SHI.get(day_gan) == time_gan:
        board_patterns.append({"名稱": "五不遇時", "性質": "兇",
                               "細節": f"時干{time_gan}克日干{day_gan}"})

    # ---- 時干入墓 ----
    if time_ganzhi in RU_MU_HOURS:
        board_patterns.append({"名稱": "時干入墓", "性質": "兇",
                               "細節": f"{time_ganzhi}時（《煙波釣叟歌》）"})
    elif time_ganzhi in RU_MU_HOURS_TONGZONG:
        board_patterns.append({"名稱": "時干入墓", "性質": "兇",
                               "細節": f"{time_ganzhi}時（僅見《奇門遁甲統宗》）"})

    # ---- 暗干（飛干法：值使門落宮起時干，陽遁順洛書宮序、陰遁逆宮序布九干；甲遁入旬首隱儀）----
    is_yang_dun = result["節氣"]["陰陽遁"] == "陽遁"
    eff_shi_gan = hidden_yi if time_gan == "甲" else time_gan
    zhi_shi_palace = result["值使"]["最終落宮"]
    start_idx = QILIU_ORDER.index(eff_shi_gan)
    fei_gan = {}
    for k in range(9):
        if is_yang_dun:
            g = (zhi_shi_palace - 1 + k) % 9 + 1
        else:
            g = (zhi_shi_palace - 1 - k) % 9 + 1
        fei_gan[g] = QILIU_ORDER[(start_idx + k) % 9]

    # ---- 逐宮：門迫／門受制／擊刑／入墓／三奇配吉門／十干克應／暗干 ----
    palace_geju = {}
    for g in "123456789":
        p = palaces[g]
        gong = int(g)
        items = []
        branch_hidden = []
        for b in GONG_BRANCHES[gong]:
            branch_hidden.extend(BRANCH_HIDDEN[b])
        door = p["八門"]
        if gong != 5 and door and door in DOOR_WUXING:
            dw, gw = DOOR_WUXING[door], GONG_WUXING[gong]
            if WUXING_KE.get(dw) == gw:
                items.append({"名稱": "門迫", "性質": "兇",
                             "細節": f"{door}({dw})克{p['宮名']}({gw})"})
            elif WUXING_KE.get(gw) == dw:
                nature = "兇" if door in ("開門", "休門", "生門") else "中"
                items.append({"名稱": "門受制", "性質": nature,
                             "細節": f"{door}({dw})受{p['宮名']}({gw})克"})
        # 六儀擊刑：逐宮檢查天盤六儀是否落其固定擊刑宮
        for ts in p["天盤干"]:
            if LIUYI_JIXING.get(ts) == gong:
                items.append({"名稱": "擊刑", "性質": "兇",
                             "細節": f"天盤{ts}落{p['宮名']}（六儀擊刑固定宮）"})
        # 天盤干入五行墓庫宮
        for ts in p["天盤干"]:
            if STEM_TOMB_GONG.get(ts) == gong:
                items.append({"名稱": "天盤干入墓", "性質": "兇",
                             "細節": f"天盤{ts}落{p['宮名']}（五行墓庫）"})
        # 三奇入墓（古籍主流單干墓：乙坤、丙乾、丁艮；與五行墓庫並存別注）
        for ts in p["天盤干"]:
            if SANQI_TOMB_GONG.get(ts) == gong:
                items.append({"名稱": "三奇入墓", "性質": "兇",
                             "細節": f"天盤{ts}落{p['宮名']}（三奇入墓：乙坤丙乾丁艮）"})
        # 三奇配吉門
        if gong != 5:
            for ts in p["天盤干"]:
                if (ts, door) in SANQI_DOOR:
                    items.append({"名稱": "三奇配吉門", "性質": "吉",
                                 "細節": f"{ts}+{door}"})
        # 十干克應（天盤干加地盤干）
        keju = []
        for ts in p["天盤干"]:
            di = p["地盤干"]
            name = GEJU_TEN_STEMS.get((ts, di))
            tw, dw2 = GAN_WUXING.get(ts, ""), GAN_WUXING.get(di, "")
            if WUXING_SHENG.get(tw) == dw2:
                rel = "天生地"
            elif WUXING_KE.get(tw) == dw2:
                rel = "天克地"
            elif WUXING_SHENG.get(dw2) == tw:
                rel = "地生天"
            elif WUXING_KE.get(dw2) == tw:
                rel = "地克天"
            else:
                rel = "比和"
            keju.append({"天盤": ts, "地盤": di, "格名": name,
                         "性質": GEJU_NATURE.get(name, ""), "五行關係": rel})
        palace_geju[g] = {"暗干": fei_gan.get(gong, ""), "宮藏干": branch_hidden,
                          "格局": items, "十干克應": keju}

    return {"全盤": board_patterns, "逐宮": palace_geju}


# ======================== v1.2.0 用神分析（rule_profile: zenor_default） ========================

STAR_WUXING = {"天蓬": "水", "天芮": "土", "天衝": "木", "天輔": "木", "天禽": "土",
               "天心": "金", "天柱": "金", "天任": "土", "天英": "火"}

MONTH_WUXING = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土",
                "巳": "火", "午": "火", "未": "土", "申": "金", "酉": "金",
                "戌": "土", "亥": "水"}

# 六甲旬首遁儀（甲子戊、甲戌己、甲申庚、甲午辛、甲辰壬、甲寅癸）
XUN_YI = ["戊", "己", "庚", "辛", "壬", "癸"]

# 取用表：依 GPT 監督規格（通用＋旨歸卷八財用＋元靈經卷十感情；
# 創作／影像／研發／發布／深創／新認識＝澤諾現代應用規則，與古籍規則分開標源）
YONGSHEN_TABLE = {
    "事業": {"主要": [("門", "開門"), ("日干",)], "輔助": [("值符",), ("時干",)],
             "源": "古籍（開門主事業）"},
    "創業": {"主要": [("門", "開門"), ("門", "生門")], "輔助": [("干", "戊"), ("日干",), ("值使",)],
             "源": "古籍＋旨歸卷八（戊為財主）"},
    "商業求財": {"主要": [("門", "生門"), ("干", "戊")], "輔助": [("日干",), ("門", "開門")],
                 "源": "《奇門旨歸》卷八"},
    "貴人": {"主要": [("門", "休門"), ("值符",)], "輔助": [("門", "生門"), ("星", "天輔"), ("神", "太陰")],
             "源": "古籍（貴人兼看休生門與日干，非只看值符）"},
    "商業合作": {"主要": [("神", "六合"), ("日干",)], "輔助": [("時干",), ("門", "開門"), ("門", "生門")],
                 "源": "古籍"},
    "感情": {"主要": [("干", "乙"), ("干", "庚")], "輔助": [("神", "六合"), ("日干",)],
             "源": "《奇門遁甲元靈經》卷十（乙＝女方、庚＝男方，不因問事者性別對調）"},
    "認識新對象": {"主要": [("神", "六合"), ("日干",), ("對象",)], "輔助": [("門", "休門"), ("門", "景門")],
                   "源": "澤諾現代應用規則"},
    "寫作編劇": {"主要": [("星", "天輔"), ("門", "景門")], "輔助": [("干", "丁"), ("門", "杜門")],
                 "源": "澤諾現代應用規則"},
    "獨立深度創作": {"主要": [("門", "杜門"), ("星", "天輔")], "輔助": [("神", "太陰"), ("神", "九地")],
                     "源": "澤諾現代應用規則"},
    "影像製作": {"主要": [("門", "景門"), ("日干",)], "輔助": [("星", "天輔"), ("干", "丁"), ("值使",)],
                 "源": "澤諾現代應用規則"},
    "技術研發": {"主要": [("星", "天心"), ("門", "杜門")], "輔助": [("星", "天輔"), ("日干",)],
                 "源": "澤諾現代應用規則"},
    "作品發布": {"主要": [("門", "景門"), ("門", "開門")], "輔助": [("神", "九天"), ("值使",)],
                 "源": "澤諾現代應用規則"},
    "出行擇方": {"主要": [("目的宮",)], "輔助": [("日干",), ("時干",)],
                 "源": "古籍（以目的方位宮為用）"},
}

# 感情子類別（GPT 規格：認識新對象／評估交往對象／既有伴侶／婚姻分列）
EMOTION_SUBCATEGORIES = ("認識新對象", "評估交往對象", "既有伴侶", "婚姻")


def xun_of(ganzhi: str) -> tuple:
    """任意干支所屬旬首與遁儀（日干甲依日旬、時干甲依時旬、年命甲依年旬）。"""
    idx = ganzhi_index(ganzhi[0], ganzhi[1])
    n = idx // 10
    branch = BRANCHES[(12 - 2 * n) % 12]
    return f"甲{branch}", XUN_YI[n]


def _stem_after_dun(ganzhi: str) -> str:
    """柱干遇甲遁入本旬六儀，其餘原干。"""
    return xun_of(ganzhi)[1] if ganzhi[0] == "甲" else ganzhi[0]


def _strength(wuxing: str, month_branch: str) -> dict:
    """月令旺衰：同旺、月生相、生月休、克月囚、月克死（節氣月支基準）。"""
    m = MONTH_WUXING[month_branch]
    if wuxing == m:
        r = "旺"
    elif WUXING_SHENG.get(m) == wuxing:
        r = "相"
    elif WUXING_SHENG.get(wuxing) == m:
        r = "休"
    elif WUXING_KE.get(wuxing) == m:
        r = "囚"
    else:
        r = "死"
    return {"五行": wuxing, "月令": month_branch + m, "旺衰": r}


def get_palace_strength(palace: int, month_branch: str) -> dict:
    d = _strength(GONG_WUXING[palace], month_branch)
    d.update({"類型": "宮位", "規則來源": "月令五行旺相休囚死（土旺十八日口徑未採）"})
    return d


def get_stem_strength(stem: str, month_branch: str) -> dict:
    d = _strength(GAN_WUXING[stem], month_branch)
    d.update({"類型": "天干", "規則來源": "月令五行旺相休囚死"})
    return d


def get_door_strength(door: str, month_branch: str) -> dict:
    d = _strength(DOOR_WUXING[door], month_branch)
    d.update({"類型": "八門", "規則來源": "月令五行旺相休囚死"})
    return d


def get_star_strength(star: str, month_branch: str) -> dict:
    d = _strength(STAR_WUXING[star], month_branch)
    d.update({"類型": "九星", "規則來源": "月令五行旺相休囚死（《遁甲演義》卷三別有口徑，未混用）"})
    return d


def _wuxing_relation(a: str, b: str) -> str:
    if a == b:
        return "比和"
    if WUXING_SHENG.get(a) == b:
        return "我生"
    if WUXING_KE.get(a) == b:
        return "我克"
    if WUXING_SHENG.get(b) == a:
        return "生我"
    return "克我"


def _locate_yongshen(result: dict, spec: tuple, subject_ganzhi: str,
                     target_ganzhi: str = None, direction_palace: int = None):
    """解析用神落宮。回傳 (描述dict or None)。甲干一律先遁本旬六儀再查天盤。"""
    kind, *rest = spec
    name = rest[0] if rest else None
    palaces = result["九宮"]
    if kind == "日干":
        stem = _stem_after_dun(subject_ganzhi)
    elif kind == "時干":
        stem = _stem_after_dun(result["輸入"]["四柱"]["時柱"])
    elif kind == "對象":
        if not target_ganzhi:
            return {"類型": kind, "名": "對象（未提供年命）", "落宮": None}
        stem = _stem_after_dun(target_ganzhi)
    elif kind == "干":
        stem = name
    else:
        stem = None
    if stem:
        for g in "123456789":
            if stem in palaces[g]["天盤干"]:
                return {"類型": "天干", "名": stem, "落宮": int(g), "宮名": palaces[g]["宮名"]}
        return {"類型": "天干", "名": stem, "落宮": None}
    if kind == "門":
        for g in "123456789":
            if palaces[g]["八門"] == name:
                return {"類型": "八門", "名": name, "落宮": int(g), "宮名": palaces[g]["宮名"]}
    elif kind == "星":
        for g in "123456789":
            if name in palaces[g]["九星"]:
                return {"類型": "九星", "名": name, "落宮": int(g), "宮名": palaces[g]["宮名"]}
    elif kind == "神":
        for g in "123456789":
            if palaces[g]["八神"] == name:
                return {"類型": "八神", "名": name, "落宮": int(g), "宮名": palaces[g]["宮名"]}
    elif kind == "值符":
        zf = result["值符"]
        return {"類型": "值符", "名": zf["星"], "落宮": zf["最終落宮"],
                "宮名": palaces[str(zf["最終落宮"])]["宮名"]}
    elif kind == "值使":
        zs = result["值使"]
        return {"類型": "值使", "名": zs["門"], "落宮": zs["最終落宮"],
                "宮名": palaces[str(zs["最終落宮"])]["宮名"]}
    elif kind == "目的宮":
        if direction_palace:
            return {"類型": "目的宮", "名": palaces[str(direction_palace)]["方位"],
                    "落宮": direction_palace, "宮名": palaces[str(direction_palace)]["宮名"]}
        return {"類型": "目的宮", "名": "未提供方位", "落宮": None}
    return None


def analyze_yongshen(result: dict, purpose: str, subject_ganzhi: str = None,
                     target_ganzhi: str = None, direction_palace: int = None,
                     year_natal_ganzhi: str = None) -> dict:
    """v1.2.1 用神分析：取用→落宮（天盤＋地盤）→旺衰→主客生剋→克應→
    支持／阻礙／矛盾。日干（本人）、時干（事）、年命（先天）三者分離。
    不輸出任意吉兇分數。subject_ganzhi＝日柱（預設取盤面日柱）。"""
    if purpose not in YONGSHEN_TABLE:
        raise ValueError(f"未知事項 {purpose}，可用：{'、'.join(YONGSHEN_TABLE)}")
    table = YONGSHEN_TABLE[purpose]
    gz = result["輸入"]["四柱"]
    subject = subject_ganzhi or gz["日柱"]
    month_branch = gz["月柱"][1]
    palaces = result["九宮"]

    def enrich(loc):
        if not loc or loc.get("落宮") is None:
            return loc
        g = str(loc["落宮"])
        p = palaces[g]
        out = dict(loc)
        out["宮旺衰"] = get_palace_strength(loc["落宮"], month_branch)["旺衰"]
        if loc["類型"] == "天干":
            out["干旺衰"] = get_stem_strength(loc["名"], month_branch)["旺衰"]
            # 用神地盤定位：同干在地盤之宮（另存，不覆蓋天盤落宮）
            for gg in "123456789":
                if palaces[gg]["地盤干"] == loc["名"]:
                    out["地盤落宮"] = int(gg)
                    out["地盤宮名"] = palaces[gg]["宮名"]
                    break
        elif loc["類型"] == "八門":
            out["門旺衰"] = get_door_strength(loc["名"], month_branch)["旺衰"]
        elif loc["類型"] == "九星":
            out["星旺衰"] = get_star_strength(loc["名"], month_branch)["旺衰"]
        out["空亡"] = p["空亡"]
        out["本宮格局"] = [i["名稱"] for i in p["本宮格局"]]
        # 十干克應納入用神分析
        out["本宮克應"] = [{"天盤": k["天盤"], "地盤": k["地盤"], "格名": k["格名"],
                            "性質": k["性質"]} for k in p["十干克應"]]
        return out

    subject_loc = enrich(_locate_yongshen(result, ("日干",), subject, target_ganzhi, direction_palace))
    mains = [enrich(_locate_yongshen(result, s, subject, target_ganzhi, direction_palace))
             for s in table["主要"]]
    auxs = [enrich(_locate_yongshen(result, s, subject, target_ganzhi, direction_palace))
            for s in table["輔助"]]

    # 三才分離：本人（日干）、事（時干）、先天年命各自定位
    shi_loc = enrich(_locate_yongshen(result, ("時干",), subject, target_ganzhi, direction_palace))
    natal_loc = {"類型": "年命", "名": "未提供年命", "落宮": None}
    if year_natal_ganzhi:
        natal_stem = _stem_after_dun(year_natal_ganzhi)
        natal_loc = {"類型": "年命", "名": natal_stem, "落宮": None}
        for g in "123456789":
            if natal_stem in palaces[g]["天盤干"]:
                natal_loc = enrich({"類型": "年命", "名": natal_stem,
                                    "落宮": int(g), "宮名": palaces[g]["宮名"]})
                break

    # 感情軸：乙（女方）、庚（男方）、六合（媒合）直接關係
    emotion = None
    if purpose in ("感情", "認識新對象"):
        loc_yi = enrich(_locate_yongshen(result, ("干", "乙"), subject))
        loc_geng = enrich(_locate_yongshen(result, ("干", "庚"), subject))
        loc_liu = enrich(_locate_yongshen(result, ("神", "六合"), subject))
        emotion = {"乙(女方)": loc_yi, "庚(男方)": loc_geng,
                   "六合(媒合)": loc_liu, "關係": []}
        if loc_yi and loc_geng and loc_yi.get("落宮") and loc_geng.get("落宮"):
            emotion["關係"].append({
                "對": "乙vs庚",
                "關係": _wuxing_relation(GONG_WUXING[loc_yi["落宮"]],
                                         GONG_WUXING[loc_geng["落宮"]])})
        for who, wl in (("乙", loc_yi), ("庚", loc_geng)):
            if wl and wl.get("落宮") and loc_liu and loc_liu.get("落宮"):
                emotion["關係"].append({
                    "對": f"六合vs{who}",
                    "關係": _wuxing_relation(GONG_WUXING[loc_liu["落宮"]],
                                             GONG_WUXING[wl["落宮"]])})

    # 主客生剋：各主要用神宮 vs 日干宮
    keke = []
    if subject_loc and subject_loc.get("落宮"):
        day_el = GONG_WUXING[subject_loc["落宮"]]
        for m in mains:
            if m and m.get("落宮"):
                rel = _wuxing_relation(day_el, GONG_WUXING[m["落宮"]])
                keke.append({"用神": f"{m['名']}({GONG_WUXING[m['落宮']]})",
                             "日干宮": f"{subject_loc['宮名']}({day_el})",
                             "關係": rel,
                             "同宮": m["落宮"] == subject_loc["落宮"],
                             "判讀方向": {"生我": "得到支援、資源", "我生": "主動付出、消耗",
                                          "克我": "壓力、限制", "我克": "主導、控制，但可能費力",
                                          "比和": "協調、相容或競爭"}[rel]})

    support, block, conflict = [], [], []
    for m in mains + auxs:
        if not m or m.get("落宮") is None:
            continue
        label = f"{m['名']}落{m['宮名']}"
        wx_state = m.get("干旺衰") or m.get("門旺衰") or m.get("星旺衰") or m.get("宮旺衰")
        if wx_state in ("旺", "相"):
            support.append(f"{label}（{wx_state}）")
        elif wx_state in ("休", "囚", "死"):
            block.append(f"{label}（{wx_state}）")
        if m["空亡"]:
            block.append(f"{label}落空亡")
        for pat in m["本宮格局"]:
            entry = f"{label}見{pat}"
            if any(i["性質"] == "吉" for i in palaces[str(m['落宮'])]["本宮格局"] if i["名稱"] == pat):
                support.append(entry)
            elif pat in ("門受制",) and m["名"] not in ("開門", "休門", "生門"):
                pass
            else:
                block.append(entry)
    board = result["格局"]["全盤"]
    for b in board:
        (support if b["性質"] == "吉" else block).append(f"全盤{b['名稱']}")
    sup_names = {s.split("見")[-1] for s in support if "見" in s}
    blk_names = {s.split("見")[-1] for s in block if "見" in s}
    for n in sup_names & blk_names:
        conflict.append(f"{n}吉兇並見，須合旺衰與用神主次另斷")
    # 同宮吉兇格局並見
    for m in mains:
        if m and m.get("落宮") is not None:
            pats = palaces[str(m["落宮"])]["本宮格局"]
            if any(i["性質"] == "吉" for i in pats) and any(i["性質"] == "兇" for i in pats):
                conflict.append(f"{m['名']}落{m['宮名']}吉兇格局並見："
                                f"{'、'.join(i['名稱'] for i in pats)}")
    # 生我不必然吉：用神生我但自身休囚／空亡 → 矛盾
    for k in keke:
        m = next((x for x in mains if x and x["名"] in k["用神"]), None)
        if m and k["關係"] == "生我" and (m.get("空亡") or
           (m.get("干旺衰") or m.get("門旺衰") or m.get("星旺衰")) in ("休", "囚", "死")):
            conflict.append(f"{k['用神']}生我然自身休囚或空亡，生力打折")

    return {
        "analysis_version": "1.2.1",
        "purpose": purpose,
        "rule_profile": "zenor_default",
        "用神": {"本人": subject_loc, "主要用神": mains, "輔助用神": auxs},
        "三才": {"本人日干": subject_loc, "事時干": shi_loc, "年命": natal_loc},
        "感情乙庚六合": emotion,
        "旺衰分析": {"月令基準": f"{gz['月柱']}月（節氣月支）",
                     "口徑": "旺相休囚死；土旺十八日未採",
                     "四函數": "get_palace_strength／get_stem_strength／get_door_strength／get_star_strength"},
        "宮位生剋": keke,
        "支持條件": support,
        "阻礙條件": block,
        "矛盾訊號": conflict,
        "全盤格局": board,
        "規則來源": [table["源"], "取用表：GPT監督規格 2026-12-18"],
        "適用限制": ["無任意吉兇分數", "現代應用規則（創作／影像／研發／發布／深創／新認識）待實際案例驗證",
                   "感情乙庚不因問事者性別對調"],
    }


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
            "最終落宮": target_palace,
        },
        "值使": {
            "門": zhi_shi_door,
            "原宮": zhi_shi_original_palace,
            "寄宮": zhi_shi_effective_palace,
            "最終落宮": door_target,
        },
        "九宮": {},
    }

    GONG_NAME = {1: "坎一宮", 2: "坤二宮", 3: "震三宮", 4: "巽四宮",
                 5: "中五宮", 6: "乾六宮", 7: "兌七宮", 8: "艮八宮", 9: "離九宮"}
    GONG_FANGWEI = {1: "北", 2: "西南", 3: "東", 4: "東南", 5: "中",
                    6: "西北", 7: "西", 8: "東北", 9: "南"}
    for gong in range(1, 10):
        if gong == 5:
            result["九宮"][str(gong)] = {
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
        result["九宮"][str(gong)] = {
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

    # ---- 格局判斷（暗干飛干、門迫、擊刑、入墓、克應、伏反吟等）----
    geju = analyze_geju(result)
    for g in "123456789":
        result["九宮"][g]["暗干"] = geju["逐宮"][g]["暗干"]
        result["九宮"][g]["宮藏干"] = geju["逐宮"][g]["宮藏干"]
        result["九宮"][g]["本宮格局"] = geju["逐宮"][g]["格局"]
        result["九宮"][g]["十干克應"] = geju["逐宮"][g]["十干克應"]
    result["格局"] = {"全盤": geju["全盤"],
                     "暗干流派": "飛干法：值使門落宮起時干，陽遁順洛書宮序、陰遁逆宮序布九干（另派《旨歸》飛盤輪轉法未採）",
                     "門迫宮": [g for g in "123456789"
                               if any(i["名稱"] == "門迫" for i in geju["逐宮"][g]["格局"])],
                     "擊刑宮": [g for g in "123456789"
                               if any(i["名稱"] == "擊刑" for i in geju["逐宮"][g]["格局"])],
                     "入墓宮": [g for g in "123456789"
                               if any(i["名稱"] == "天盤干入墓" for i in geju["逐宮"][g]["格局"])]}

    return result


if __name__ == "__main__":
    import json
    import sys

    argv = [a for a in sys.argv[1:] if not a.startswith("--purpose")]
    purpose = None
    if "--purpose" in sys.argv:
        i = sys.argv.index("--purpose")
        purpose = sys.argv[i + 1] if i + 1 < len(sys.argv) else None

    if len(argv) >= 3:
        year = int(argv[0])
        month = int(argv[1])
        day = int(argv[2])
        hour = int(argv[3]) if len(argv) >= 4 else 0
        minute = int(argv[4]) if len(argv) >= 5 else 0
        second = int(argv[5]) if len(argv) >= 6 else 0
    else:
        now = datetime.now()
        year, month, day = now.year, now.month, now.day
        hour, minute, second = now.hour, now.minute, now.second

    r = paipan(year, month, day, hour, minute, second)
    if purpose:
        r["analysis"] = analyze_yongshen(r, purpose)
    print(json.dumps(r, ensure_ascii=False, indent=2))
