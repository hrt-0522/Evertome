"""役に共通の設定：持たせる道具、試行と周の上限、執筆が動かす機械の検査のコマンド。

実行・仕上げ・修正のフェーズで同じものを使う。
"""

import sys
from pathlib import Path
from typing import Any

from textbook_creator.application.services import services_of
from textbook_creator.workflow import NodeContext

ROUNDS_PER_ATTEMPT = 2  # 1 試行あたりの「書く → 検査」の周の数（教科書のループと同じ）


MAX_ATTEMPTS = 2  # 章ごとの試行の上限。超えたら要確認にして脇に置く


READ_TOOLS = ("Read", "Glob", "Grep")


WEB_TOOLS = ("WebFetch", "WebSearch")


def check_command() -> str:
    """執筆が動かす機械の検査（ループと同じ Python で動かす）。"""
    return f"{sys.executable} -m textbook_creator chapter --book ."


def writer_tools() -> tuple[str, ...]:
    return (*READ_TOOLS, "Write", "Edit", *WEB_TOOLS, f"Bash({check_command()}:*)")


# コードの検証役（#68）：Bash は OS のサンドボックスの中だけで動かす。書けるのは作業の場所（本の
# フォルダ）だけで、守るファイルはフックと前後の比較で止める。通信はパッケージの置き場だけにし、
# 外のサービス（有料の API・クラウド）にはつながない（API キーを使わせない）
VERIFY_DOMAINS = (
    "pypi.org",
    "files.pythonhosted.org",
    "registry.npmjs.org",
)
VERIFY_SANDBOX: dict[str, Any] = {
    "enabled": True,
    "autoAllowBashIfSandboxed": True,
    "allowUnsandboxedCommands": False,  # サンドボックスの外で動かし直す逃げ道を閉じる
    "failIfUnavailable": True,  # サンドボックスが使えなければ、外で動かさずに失敗する
    "network": {"allowedDomains": list(VERIFY_DOMAINS), "allowLocalBinding": True},
}
VERIFY_ENV = {
    "PYTHONDONTWRITEBYTECODE": "1",  # code/ に __pycache__ を作らない（原稿の変更になる）
    "PIP_DISABLE_PIP_VERSION_CHECK": "1",
    "npm_config_update_notifier": "false",
    # CPU での学習など、数十分かかるコマンドを最後まで待てるようにする（Bash の上限を 2 時間。#91）
    "BASH_MAX_TIMEOUT_MS": str(2 * 60 * 60 * 1000),
}


def verifier_tools() -> tuple[str, ...]:
    return (*READ_TOOLS, "Write", "Edit", "Bash")


def screen_edits(node_context: NodeContext) -> list[Path]:
    """人が画面でいつでも書き換えるファイル（役の shared_paths。#43）。

    エージェントには書かせない（守るファイルに入れてフックで止める）が、セッションの途中に
    人が書き換えることはあるので、セッションの前後で変わっていても取り決め違反にしない。
    """
    paths = services_of(node_context).paths
    return [
        paths.meta_path,  # 「採用したら自動で直す」
        paths.revise_dir,  # 修正項目の採用・見送り・足す
        paths.ledger_path,  # 台帳の候補の承認・書き換え・却下
        paths.requirements_dir,  # 要件定義の対話・下書き
        paths.assets_dir,  # 人が置く素材
    ]
