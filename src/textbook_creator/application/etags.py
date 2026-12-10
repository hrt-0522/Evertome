"""直せる資源の印（HTTP の ETag の形）と、読んだあとにほかで直されたときの誤り（#144・#145）。

直す操作は、読んだときの印を受け取り、今の印と違えば StaleError で断る（後から書いたほうが
黙って勝たないようにする）。入口（API）は StaleError を 412 にする。
"""

import hashlib
import json
from typing import Any

from pydantic import BaseModel


class StaleError(Exception):
    """渡された印が今の中身と合わない（読んだあとに、ほかで直された）。"""


def etag_of_bytes(content: bytes) -> str:
    """中身の印。引用符で囲んだ形（HTTP の ETag）。"""
    return '"' + hashlib.sha256(content).hexdigest()[:20] + '"'


def etag_of_json(value: Any) -> str:
    """JSON にできる値の印。項目の並びに左右されない。"""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return etag_of_bytes(text.encode("utf-8"))


def check_etag(expected: str, current: str, message: str) -> None:
    if expected != current:
        raise StaleError(message)


class StaleItemError(StaleError):
    """修正項目や台帳の決めごとが、読んだあとにほかで直された（#147）。"""


def item_etag(item: BaseModel) -> str:
    """1 項目（修正項目・台帳の決めごと）の今の印。確かめてから書くまでは、項目の置き場の
    ロックで囲む（確かめたあとに、直すループや振り分けが書き換えることはない）。"""
    return etag_of_json(item.model_dump(mode="json"))


def check_item_etag(item: BaseModel, expected: str, label: str) -> None:
    if expected != item_etag(item):
        raise StaleItemError(
            f"この{label}は、読んだあとにほかで直されました。読み直してから直してください"
        )
