"""資源をまたいで使う型。"""

from typing import Any

from pydantic import BaseModel, ConfigDict, JsonValue, RootModel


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
