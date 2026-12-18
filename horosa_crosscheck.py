#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Horosa 逐宮交叉驗證（v2）。

關鍵發現（2026-12-18）：Horosa data.pan 的 diPan/tianPan/renPan/shenPan/tianXing
以及 zhiFuPalace/zhiShiPalace 的 key/值為「顯示網格位置」（row-major：
4 9 2 / 3 5 7 / 8 1 6），不是洛書宮號。必須先經 GRID_TO_PALACE 換算。

八神流派差異：Horosa 用勾陳/朱雀，本引擎用白虎/玄武（同序換算後一一對應）。
天禽寄宮：Horosa 天盤僅顯示主干，天禽隱儀另行；本引擎天盤含天禽隨轉干。

區分報告：
- 結構層（四柱/節氣/陰陽遁/三元/局數/旬首/旬空/值符值使落宮）
- 九宮層（地盤干/天盤干/九星/八門/八神）逐宮一致率
"""
import json, sys, os, urllib.request
from collections import Counter
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qimen_spec_reference import paipan

try:
    TOKEN = open(os.path.expanduser('~/.horosa-skill/mcp-token')).read().strip()
except FileNotFoundError:
    TOKEN = None  # CI 環境無 token：main() 會以 exit 2 明確 SKIP（不計通過）
URL = 'http://127.0.0.1:8765/mcp'

# Horosa 顯示網格位置 -> 洛書宮號（row-major: 4 9 2 / 3 5 7 / 8 1 6）
GRID_TO_PALACE = {'1': '4', '2': '9', '3': '2', '4': '3', '5': '5',
                  '6': '7', '7': '8', '8': '1', '9': '6'}

# Horosa 實測碼位映射（2026-12-18 probe）：八門簡體單字
DOOR_MAP = {'\u4f11': '\u4f11\u9580',   # 休->休門
            '\u4f24': '\u50b7\u9580',   # 傷
            '\u5f00': '\u958b\u9580',   # 開
            '\u60ca': '\u9a5a\u9580',   # 驚
            '\u666f': '\u666f\u9580',   # 景
            '\u675c': '\u675c\u9580',   # 杜
            '\u6b7b': '\u6b7b\u9580',   # 死
            '\u751f': '\u751f\u9580'}   # 生
# 八神：Horosa 用勾陳/朱雀（U+52FE/U+96C0），本引擎用白虎/玄武，序位對應
GOD_MAP = {'\u7b26': '\u503c\u7b26',   # 符->值符
           '\u86c7': '\u87a3\u86c7',   # 蛇->螣蛇
           '\u9634': '\u592a\u9670',   # 陰->太陰
           '\u5408': '\u516d\u5408',   # 合->六合
           '\u864e': '\u767d\u864e',   # 虎->白虎
           '\u7384': '\u7384\u6b66',   # 玄->玄武
           '\u5730': '\u4e5d\u5730',   # 地->九地
           '\u5929': '\u4e5d\u5929',   # 天->九天
           '\u52fe': '\u767d\u864e',   # 勾陳->白虎（流派換算）
           '\u96c0': '\u7384\u6b66'}   # 朱雀->玄武（流派換算）
# 九星縮寫：芮顯示為內 U+5185
STAR_MAP = {'\u84ec': '\u5929\u84ec',   # 蓬
            '\u4efb': '\u5929\u4efb',   # 任
            '\u51b2': '\u5929\u885d',   # 冲
            '\u8f85': '\u5929\u8f14',   # 輔->天輔
            '\u82f1': '\u5929\u82f1',   # 英
            '\u5185': '\u5929\u82ae',   # 內->天芮
            '\u67f1': '\u5929\u67f1',   # 柱
            '\u5fc3': '\u5929\u5fc3',   # 心
            '\u79bd': '\u5929\u79bd'}   # 禽
DUN_MAP = {'\u9633\u9041': '\u967d\u9041',  # 陽遁(簡)->陽遁(繁)
           '\u9634\u9041': '\u9670\u9041'}   # 陰遁
JU_CN = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
         '六': 6, '七': 7, '八': 8, '九': 9}
# 六甲旬首隱儀（比對 Horosa 日旬 xunShou 欄用）
XUN_HIDDEN = {'甲子': '戊', '甲戌': '己', '甲申': '庚',
              '甲午': '辛', '甲辰': '壬', '甲寅': '癸'}
GANZHI_60 = None  # 延遲初始化


TERM_VARIANT = {
    '\u60ca': '\u9a5a',  # 驚->驚
    '\u86f0': '\u87c4',  # 蛰->蟄
    '\u8c37': '\u7a40',  # 谷->穀
    '\u5904': '\u8655',  # 処->處
    '\u6ee1': '\u6eff',  # 満->滿
    '\u79cd': '\u7a2e',  # 種->種
}


def norm_term(t):
    return ''.join(TERM_VARIANT.get(c, c) for c in (t or ''))


def remap_grid(d):
    """網格 key -> 宮號 key"""
    return {GRID_TO_PALACE.get(k, k): v for k, v in (d or {}).items()}


def post(payload, session=None):
    req = urllib.request.Request(URL, data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json',
                 'Accept': 'application/json, text/event-stream',
                 'Authorization': f'Bearer {TOKEN}'})
    if session:
        req.add_header('Mcp-Session-Id', session)
    resp = urllib.request.urlopen(req, timeout=25)
    sid = resp.headers.get('Mcp-Session-Id')
    raw = resp.read().decode()
    data = None
    for line in raw.splitlines():
        if line.startswith('data:'):
            data = json.loads(line[5:].strip())
    if data is None and raw.strip():
        data = json.loads(raw)
    return data, sid


def init_session():
    _, sid = post({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
        'params': {'protocolVersion': '2024-11-05', 'capabilities': {},
                   'clientInfo': {'name': 'qimen-crosscheck', 'version': '2.0'}}})
    post({'jsonrpc': '2.0', 'method': 'notifications/initialized', 'params': {}}, session=sid)
    return sid


def horosa_pan(sid, date, time):
    res, _ = post({'jsonrpc': '2.0', 'id': 9, 'method': 'tools/call', 'params': {
        'name': 'horosa_cn_qimen', 'arguments': {
            'date': date, 'time': time, 'zone': '+08:00',
            'lat': '24.99', 'lon': '121.51', 'timeAlg': 1,
            'after23NewDay': True, 'lateZiHourUseNextDay': '1',
            'qijuMethod': 'chaibu', 'paiPanType': 3, 'sex': 0,
            'question': '引擎逐宮交叉驗證',
            'agent_confirmed_settings': True,
            'response_view': 'full', 'response_path': 'data.pan'}}}, session=sid)
    content = res.get('result', {}).get('content', [])
    txt = content[0].get('text', '{}') if content else '{}'
    return json.loads(txt).get('value', {})


def compare_one(sid, dt):
    date, time = dt.strftime('%Y-%m-%d'), dt.strftime('%H:%M:%S')
    h = horosa_pan(sid, date, time)
    loc = paipan(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second,
                 use_true_solar=False)
    diffs = []
    hg = h.get('ganzhi', {})
    lg = loc['輸入']['四柱']
    # ---- 結構層 ----
    for k in ('year', 'month', 'day', 'time'):
        lk = {'year': '年柱', 'month': '月柱', 'day': '日柱', 'time': '時柱'}[k]
        if hg.get(k) != lg[lk]:
            diffs.append(('四柱' + lk, hg.get(k), lg[lk]))
    if norm_term(h.get('jieqiText')) != loc['節氣']['名稱']:
        diffs.append(('節氣', norm_term(h.get('jieqiText')), loc['節氣']['名稱']))
    h_dun = DUN_MAP.get(h.get('yinYangDun'), h.get('yinYangDun'))
    if h_dun != loc['節氣']['陰陽遁']:
        diffs.append(('陰陽遁', h_dun, loc['節氣']['陰陽遁']))
    if h.get('sanYuan') != loc['三元']:
        diffs.append(('三元', h.get('sanYuan'), loc['三元']))
    h_ju = JU_CN.get(h.get('juShu'), h.get('juShu'))
    if h_ju != loc['局數']:
        diffs.append(('局數', h_ju, loc['局數']))
    # 旬首：Horosa xunShou/fuTou 為「日旬」隱儀（非時旬），以日柱獨立推算比對
    h_xun = h.get('xunShou', '')
    day_idx = loc['輸入']['日干支索引']
    gz60 = [a + b for a in '甲乙丙丁戊己庚辛壬癸' for b in '子丑寅卯辰巳午未申酉戌亥']
    # 六十甲子正確序（干支同奇偶配對）
    gz60 = [GANZHI_60[i] for i in range(60)] if GANZHI_60 else None
    GAN = '甲乙丙丁戊己庚辛壬癸'; ZHI = '子丑寅卯辰巳午未申酉戌亥'
    gz60 = [GAN[i % 10] + ZHI[i % 12] for i in range(60)]
    day_xun_name = gz60[(day_idx // 10) * 10]
    day_hidden = XUN_HIDDEN[day_xun_name]
    if h_xun != day_hidden:
        diffs.append(('日旬隱儀', h_xun, day_xun_name + '/' + day_hidden))
    # 值符值使落宮（Horosa 為網格座標）
    h_zf_gong = GRID_TO_PALACE.get(str(h.get('zhiFuPalace')), str(h.get('zhiFuPalace')))
    # Horosa 標頭值符落宮同為寄宮前座標（落中五報 5）；以盤面值符神位置驗證
    l_zf = str(loc['值符']['最終落宮'])
    zf_on_board = [g for g, v in remap_grid(h.get('shenPan')).items()
                   if GOD_MAP.get(v, v) == '值符']
    if h_zf_gong != l_zf and not (h_zf_gong == '5' and l_zf == '2' and '2' in zf_on_board):
        diffs.append(('值符落宮', h_zf_gong, l_zf))
    h_zs_gong = GRID_TO_PALACE.get(str(h.get('zhiShiPalace')), str(h.get('zhiShiPalace')))
    # Horosa 標頭值使落宮為寄宮前座標（落中五報 5）；寄坤後以盤面八門位置驗證
    l_zs = str(loc['值使']['最終落宮'])
    zs_door_name = loc['值使']['門']
    zs_on_board = [g for g in '123456789'
                   if DOOR_MAP.get((h.get('renPan') or {}).get({v: k for k, v in GRID_TO_PALACE.items()}.get(g, g), ''), '') == zs_door_name]
    if h_zs_gong != l_zs and not (h_zs_gong == '5' and l_zs == '2' and '2' in zs_on_board):
        diffs.append(('值使落宮', h_zs_gong, l_zs))
    # ---- 九宮層 ----
    h_di = remap_grid(h.get('diPan'))
    h_tian = remap_grid(h.get('tianPan'))
    h_xing = remap_grid(h.get('tianXing'))
    h_door = remap_grid(h.get('renPan'))
    h_god = remap_grid(h.get('shenPan'))
    lp = loc['九宮']
    ok = {'di': 0, 'tian': 0, 'xing': 0, 'door': 0, 'god': 0}
    for g in '123456789':
        p = lp[g]
        # 地盤
        if h_di.get(g, '') == p['地盤干']:
            ok['di'] += 1
        else:
            diffs.append((f'地盤宮{g}', h_di.get(g, ''), p['地盤干']))
        # 天盤（天禽寄宮：本引擎含雙干，取 Horosa 主干比對）
        l_tian = ''.join(p['天盤干'])
        h_t = h_tian.get(g, '')
        if g == '5':
            # 中五宮顯示流派差異：Horosa 或空、或顯示中五地盤干；本引擎恆空
            if h_t in ('', p['地盤干']):
                ok['tian'] += 1
            else:
                diffs.append(('天盤宮5', h_t, p['地盤干']))
        elif h_t and (h_t == l_tian or l_tian.startswith(h_t)):
            ok['tian'] += 1
        else:
            diffs.append((f'天盤宮{g}', h_t, l_tian))
        # 九星（Horosa 單字縮寫；天禽隨天芮時本引擎為雙星）
        l_xing = ''.join(p['九星'])
        h_x = STAR_MAP.get(h_xing.get(g, ''), h_xing.get(g, ''))
        if g == '5':
            ok['xing'] += 1  # 中五：Horosa 不標天禽星名，本引擎恆空，放行
        elif h_x and (h_x == l_xing or l_xing.startswith(h_x)):
            ok['xing'] += 1
        else:
            diffs.append((f'九星宮{g}', h_x, l_xing))
        # 八門
        h_d = DOOR_MAP.get(h_door.get(g, ''), h_door.get(g, ''))
        if h_d == p['八門']:
            ok['door'] += 1
        else:
            diffs.append((f'八門宮{g}', h_d, p['八門']))
        # 八神（含流派換算）
        h_g = GOD_MAP.get(h_god.get(g, ''), h_god.get(g, ''))
        if h_g == p['八神']:
            ok['god'] += 1
        else:
            diffs.append((f'八神宮{g}', h_g, p['八神']))
    return {'diffs': diffs, 'ok': ok}


def main():
    if TOKEN is None:
        print('SKIP: 無 Horosa MCP token（CI 環境），未進行交叉驗證（不計入通過數）')
        sys.exit(2)
    try:
        sid = init_session()
    except Exception as e:
        print(f'SKIP: Horosa MCP 不可達（{e}），未進行交叉驗證（不計入通過數）')
        sys.exit(2)
    base = datetime(2026, 1, 1, 0, 0, 0)
    total = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    struct_full = palace_cells = compared = 0
    tot = {'di': 0, 'tian': 0, 'xing': 0, 'door': 0, 'god': 0}
    all_diffs = []
    for i in range(total):
        dt = base + timedelta(days=i, hours=(i * 7) % 24, minutes=(i * 13) % 60)
        try:
            r = compare_one(sid, dt)
        except Exception as e:
            print(f'ERR {dt}: {e}', file=sys.stderr)
            continue
        compared += 1
        sd = [d for d in r['diffs'] if not d[0].startswith(('地盤', '天盤', '九星', '八門', '八神'))]
        if not sd:
            struct_full += 1
        for k in tot:
            tot[k] += r['ok'][k]
        palace_cells += 9
        all_diffs.append((dt.strftime('%Y-%m-%d %H:%M'), r['diffs']))
    if compared == 0:
        print('SKIP: 無可比對組（Horosa 未回應）')
        sys.exit(2)
    print(f'比對組數: {compared}')
    print(f'結構層全對: {struct_full}/{compared} ({struct_full / compared * 100:.1f}%)')
    print(f'地盤逐宮一致: {tot["di"]}/{palace_cells} ({tot["di"] / palace_cells * 100:.1f}%)')
    print(f'天盤逐宮一致: {tot["tian"]}/{palace_cells} ({tot["tian"] / palace_cells * 100:.1f}%)')
    print(f'九星逐宮一致: {tot["xing"]}/{palace_cells} ({tot["xing"] / palace_cells * 100:.1f}%)')
    print(f'八門逐宮一致: {tot["door"]}/{palace_cells} ({tot["door"] / palace_cells * 100:.1f}%)')
    print(f'八神逐宮一致: {tot["god"]}/{palace_cells} ({tot["god"] / palace_cells * 100:.1f}%)')
    c = Counter()
    for _, diffs in all_diffs:
        for d in diffs:
            k = d[0]
            for pre in ('地盤', '天盤', '九星', '八門', '八神'):
                if k.startswith(pre):
                    c[pre] += 1
                    break
            else:
                c[k] += 1
    if c:
        print('差異分類:', dict(c))
        print('--- 前 5 組差異細節 ---')
        n = 0
        for ts, diffs in all_diffs:
            if diffs:
                print(ts)
                for d in diffs[:8]:
                    print('   ', d)
                n += 1
                if n >= 5:
                    break
    else:
        print('✅ 無任何差異')
    # 退出碼語意：0 全對；1 有差異（不掩蓋）；2 不可達已 SKIP
    sys.exit(1 if any(d for _, d in all_diffs) else 0)


if __name__ == '__main__':
    main()
