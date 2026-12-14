"""エンジンの文脈を、記録の属性にする。"""

from typing import Any

from evertome.contracts import telemetry as semconv


def context_attributes(context: dict[str, Any], keys: list[str]) -> dict[str, Any]:
    """文脈のうち、トレースに残すキーだけを属性にする（値は文字列か数値に限る）。"""
    attributes = {}
    for key in keys:
        value = context.get(key)
        if isinstance(value, str | int | float | bool):
            attributes[semconv.CONTEXT_PREFIX + key] = value
    return attributes
