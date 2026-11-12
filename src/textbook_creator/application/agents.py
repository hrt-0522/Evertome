"""役に共通の設定：持たせる道具、試行と周の上限、執筆が動かす機械の検査のコマンド。

実行・仕上げ・修正のフェーズで同じものを使う。
"""

import sys

ROUNDS_PER_ATTEMPT = 2  # 1 試行あたりの「書く → 検査」の周の数（教科書のループと同じ）


MAX_ATTEMPTS = 2  # 章ごとの試行の上限。超えたら要確認にして脇に置く


READ_TOOLS = ("Read", "Glob", "Grep")


WEB_TOOLS = ("WebFetch", "WebSearch")


def check_command() -> str:
    """執筆が動かす機械の検査（ループと同じ Python で動かす）。"""
    return f"{sys.executable} -m textbook_creator chapter --book ."


def writer_tools() -> tuple[str, ...]:
    return (*READ_TOOLS, "Write", "Edit", *WEB_TOOLS, f"Bash({check_command()}:*)")
