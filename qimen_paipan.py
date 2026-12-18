#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
奇门遁甲排盘脚本 - 时家转盘奇门（拆补法）
相容入口：轉呼叫新版引擎 qimen_spec_reference.paipan()，不再維護獨立排盤算法。

用法：python3 qimen_paipan.py 年 月 日 [時 [分 [秒]]]
     python3 qimen_paipan.py  (不帶參數則使用當前時間)

輸出：完整 JSON（依據 qimen_spec_reference 輸出結構）
"""

import sys
import json
from datetime import datetime

from qimen_spec_reference import paipan


def main():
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

    result = paipan(year, month, day, hour, minute, second)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
