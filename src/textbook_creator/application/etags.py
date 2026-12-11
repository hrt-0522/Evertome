"""修正項目と台帳の決めごとの印（#147）。印の作り方と StaleError は common/etags.py。"""

from pydantic import BaseModel

from textbook_creator.common.etags import StaleError, etag_of_json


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
