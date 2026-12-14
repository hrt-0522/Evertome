"""アプリのデータの置き場所（エージェントのログイン・ID 提供元の設定など、本の外に置くもの）。

macOS では ~/Library/Application Support/Evertome、ほかでは ~/.local/share/evertome。
環境変数 EVERTOME_APP_DATA_DIR で替えられる。道具の名前を変えたので（ADR 0075・#445）、
新しい置き場がなく、古い置き場（Textbook Creator・textbook-creator）があれば、そこから移す。
"""

import logging
import sys
from pathlib import Path

from evertome.common.environment import setting

APP_DATA_SETTING = "APP_DATA_DIR"

logger = logging.getLogger(__name__)


def default_data_dir() -> Path:
    configured = setting(APP_DATA_SETTING)
    if configured:
        return Path(configured)
    home = Path.home()
    if sys.platform == "darwin":
        support = home / "Library" / "Application Support"
        return moved_from_legacy(support / "Textbook Creator", support / "Evertome")
    share = home / ".local" / "share"
    return moved_from_legacy(share / "textbook-creator", share / "evertome")


def moved_from_legacy(legacy: Path, current: Path) -> Path:
    """current がなく legacy があれば、legacy を current に移す。current を返す。"""
    if not current.exists() and legacy.is_dir():
        try:
            legacy.rename(current)
            logger.info("アプリのデータを %s から %s に移しました", legacy, current)
        except OSError:
            logger.warning("アプリのデータを %s から移せませんでした", legacy, exc_info=True)
            return legacy
    return current
