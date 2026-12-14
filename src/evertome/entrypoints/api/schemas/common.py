"""資源をまたいで使う型。"""

import re
from datetime import date
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, JsonValue, RootModel

# 型のパターンで空白とみなす文字（Python の str.isspace と同じもの）。\s は JavaScript と Python で
# 範囲が違う（\x1c〜\x1f など）ので、入口がどちらで確かめても、サーバーの確かめと同じ結果になるよう
# 書き出す。[{SPACES}] で空白、[^{SPACES}] で空白でない文字
SPACES = r"\t\n\x0b\x0c\r\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000"


class ApiModel(BaseModel):
    """API の型の土台。知らない項目は受け付けない
    （送る側の書き間違い・答えの書き漏れを見つける）。

    答えには既定値のある項目も必ず入るので、答えの型では全部の項目を必須として約束する
    （呼び出し側の型で「ないかもしれない」にならない）。"""

    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)

    @classmethod
    def of(cls, data: dict[str, Any]):
        """application が返した dict を、この型に通す。"""
        return cls.model_validate(data)


class JsonSchemaDocument(RootModel[dict[str, JsonValue]]):
    """JSON Schema の文書そのもの（要件書の項目の形など）。

    中身は JSON Schema の決まりに従う、自由な形。"""


# 中身を自由な形のまま返してよい型（tests/entrypoints/api/test_openapi.py が、ほかの型に
# 「何でも通る」ところがないかを確かめる）。足すときは、なぜ形を決められないかを型の説明に書く
FREE_FORM_SCHEMAS = frozenset(
    {"JsonSchemaDocument", "JsonValue", "RequirementsDocument", "SessionLogEntry"}
)


class NoteRef(ApiModel):
    """メモの中に入った別のメモ（言い方の code と値。domain/node_notes.py。#470）。"""

    code: str
    values: dict[str, "NoteValue"]


# メモの言い方に差し込む値：文字・数・並び・中に入ったメモ
type NoteValue = str | int | float | bool | None | NoteRef | list[NoteValue]


ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def iso_day(value: object) -> object:
    """日付は YYYY-MM-DD だけ受け付ける（Pydantic は「0」のような数を時刻として読んでしまう）。"""
    if isinstance(value, str) and not ISO_DAY.fullmatch(value):
        raise ValueError("日付は YYYY-MM-DD で書いてください")
    return value


Day = Annotated[date, BeforeValidator(iso_day)]
