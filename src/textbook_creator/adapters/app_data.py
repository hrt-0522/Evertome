"""アプリのデータの置き場所（エージェントのログイン・ID 提供元の設定など、本の外に置くもの）。

macOS では ~/Library/Application Support/Textbook Creator、ほかでは
~/.local/share/textbook-creator。環境変数 TEXTBOOK_APP_DATA_DIR で替えられる。
"""

import os
import sys
from pathlib import Path

APP_DATA_ENV = "TEXTBOOK_APP_DATA_DIR"


def default_data_dir() -> Path:
    configured = os.environ.get(APP_DATA_ENV)
    if configured:
        return Path(configured)
    home = Path.home()
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "Textbook Creator"
    return home / ".local" / "share" / "textbook-creator"
