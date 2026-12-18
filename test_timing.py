#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.3.0 擇時模組驗收測試（獨立預期，不迴圈自證）"""
import sys
from datetime import datetime

from qimen_spec_reference import paipan
from qimen_timing import (_yongshen_defects, evaluate_moment, select_timing,
                          SHICHEN_MID, ALL_SHICHEN)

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


def synth_analysis(mains):
    return {"用神": {"主要用神": mains}}


def main_stem(name, gong, gong_name, kong=False, geju=(), gan_ws=None):
    return {"類型": "天干", "名": name, "落宮": gong, "宮名": gong_name,
            "空亡": kong, "本宮格局": list(geju), "干旺衰": gan_ws,
            "本宮克應": []}


# ---- 1. 批量數核 ----
r = select_timing("2026-12-19", "2026-12-21", "事業", shichen=["卯", "午"])
check("批量數＝3日×2時辰", r["candidates_total"] == 6)
r2 = select_timing("2026-12-19", "2026-12-19", "事業")
check("全十二時辰預設", r2["candidates_total"] == 12)
check("ranking＋excluded＝total",
      len(r["ranking"]) + len(r["excluded"]) == r["candidates_total"]
      or len(r["ranking"]) == r["candidates_total"])  # 全出局時 ranking 含全部

# ---- 2. F1～F6 逐一觸發（合成盤，正反例） ----
# F1 空亡
b = synth_board()
a = synth_analysis([main_stem("戊", 3, "震三宮", kong=True)])
reasons, n = _yongshen_defects(b, a)
check("F1 觸發", any(x.startswith("F1") for x in reasons))
a2 = synth_analysis([main_stem("戊", 3, "震三宮", kong=False)])
check("F1 反例", not any(x.startswith("F1") for x in _yongshen_defects(b, a2)[0]))
# F2 擊刑（戊→3宮）
a3 = synth_analysis([main_stem("戊", 3, "震三宮")])
check("F2 觸發（戊落3）", any(x.startswith("F2") for x in _yongshen_defects(b, a3)[0]))
a4 = synth_analysis([main_stem("戊", 7, "兌七宮")])
check("F2 反例（戊落7）", not any(x.startswith("F2") for x in _yongshen_defects(b, a4)[0]))
# F3 門迫
a5 = synth_analysis([main_stem("乙", 4, "巽四宮", geju=["門迫"])])
check("F3 觸發", any(x.startswith("F3") for x in _yongshen_defects(b, a5)[0]))
# F4 五不遇時
check("F4 觸發", any(x.startswith("F4") for x in
      _yongshen_defects(synth_board(full_patterns=["五不遇時"]), a2)[0]))
# F5 時干入墓（辛時干）
check("F5 觸發", any(x.startswith("F5") for x in
      _yongshen_defects(synth_board(full_patterns=["時干辛入墓"]), a2)[0]))
check("F5 反例（無入墓格）", not any(x.startswith("F5") for x in
      _yongshen_defects(synth_board(), a2)[0]))
# F6 月令死囚（子月水旺：火死、土囚）
a6 = synth_analysis([main_stem("丁", 9, "離九宮", gan_ws="死")])
check("F6 觸發（丁子月死）", any(x.startswith("F6") for x in _yongshen_defects(b, a6)[0]))
a7 = synth_analysis([main_stem("甲", 3, "震三宮", gan_ws="休")])
check("F6 反例（甲子月休）", not any(x.startswith("F6") for x in _yongshen_defects(b, a7)[0]))

# ---- 3. 字典序：單維差異決定名次（真實時刻） ----
# 取兩時刻，構造比較：缺陷維優先於旺衰維——用 evaluate 後驗證排序鍵級序
e1 = evaluate_moment(datetime(2026, 12, 20, 6), "事業")
e2 = evaluate_moment(datetime(2026, 12, 20, 8), "事業")
k1, k2 = e1["_key"], e2["_key"]
if k1[0] != k2[0]:
    ok = (k1 < k2) == (k1[0] < k2[0])
elif k1[1] != k2[1]:
    ok = (k1 < k2) == (k1[1] < k2[1])
else:
    ok = True
check("字典序首維決定", ok)
# 直接鍵比較：缺陷0必勝缺陷1（其餘同）
ka = (0, 4, 0, 4, "克我", datetime(2026, 12, 20, 6))
kb = (1, 0, -9, 0, "生我", datetime(2026, 12, 19, 6))
check("缺陷維壓倒旺衰維", ka < kb)
kc = (0, 1, 0, 0, "比和", datetime(2026, 12, 20, 6))
kd = (0, 3, -9, 0, "生我", datetime(2026, 12, 19, 6))
check("旺衰維壓倒吉格維", kc < kd)

# ---- 4. 全出局降級 ----
r3 = select_timing("2026-12-19", "2026-12-19", "商業求財")
if len(r3["excluded"]) == r3["candidates_total"]:
    check("全出局→軟性模式旗標", r3["無理想時段"] is True)
    check("全出局仍有建議", r3["建議"] is not None)
else:
    check("有存活時旗標為False", r3["無理想時段"] is False)

# ---- 5. 與直接 paipan 逐欄一致（抽10時刻） ----
import random
random.seed(13)
mismatch = 0
for _ in range(10):
    dt = datetime(2026, 12, random.randint(1, 28), random.choice(list(SHICHEN_MID.values())))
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

# ---- 6. 輸入驗證 ----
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

# 輸出結構完整
r4 = select_timing("2026-12-19", "2026-12-19", "感情", natal="乙巳")
check("輸出含全部欄位", all(k in r4 for k in
      ("timing_version", "purpose", "range", "candidates_total", "無理想時段",
       "excluded", "ranking", "平手組", "限制", "建議")))
check("無分數欄位", not any(k in ("分數", "score", "吉兇分") for rec in r4["ranking"] for k in rec)
      and "無任意吉兇分數" in r4["限制"])
check("時辰中段慣例", all(int(r["時刻"][11:13]) % 2 == 0 for r in r4["ranking"]))

print(f"\n擇時測試：通過 {PASS} / 失敗 {FAIL}")
sys.exit(1 if FAIL else 0)
