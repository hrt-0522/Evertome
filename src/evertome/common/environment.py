"""道具の環境変数を読む（ADR 0075・#445）。

名前は EVERTOME_<名前>。道具の名前を変えたので、移るあいだは古い TEXTBOOK_<名前> も読み、
使われていたら警告を出す。古い名前は改名の Issue（#444〜#449）が済んだら外す。
"""

import logging
import os
from collections.abc import Mapping

PREFIX = "EVERTOME_"
LEGACY_PREFIX = "TEXTBOOK_"

logger = logging.getLogger(__name__)


def setting(name: str, environ: Mapping[str, str] | None = None) -> str | None:
    """EVERTOME_<name> の値。なければ古い TEXTBOOK_<name>（警告を出す）。どちらもなければ None。"""
    if environ is None:
        environ = os.environ
    value = environ.get(PREFIX + name)
    if value:
        return value
    legacy = environ.get(LEGACY_PREFIX + name)
    if legacy:
        logger.warning(
            "環境変数 %s は名前が変わりました。%s を使ってください",
            LEGACY_PREFIX + name,
            PREFIX + name,
        )
        return legacy
    return None
