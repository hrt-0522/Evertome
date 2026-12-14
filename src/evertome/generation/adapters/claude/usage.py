"""Anthropic の usage を、記録の名前（約束 2）の属性にする。"""

from typing import Any

from evertome.contracts import telemetry as semconv


def usage_attributes(usage: dict[str, Any] | None) -> dict[str, int]:
    """Anthropic の usage を規約の属性にする。

    規約の input_tokens はキャッシュの読み書きを含む。Anthropic の input_tokens は
    含まないので、足し合わせる。
    """
    if not usage:
        return {}
    plain_input = int(usage.get("input_tokens") or 0)
    cache_read = int(usage.get("cache_read_input_tokens") or 0)
    cache_creation = int(usage.get("cache_creation_input_tokens") or 0)
    return {
        semconv.INPUT_TOKENS: plain_input + cache_read + cache_creation,
        semconv.OUTPUT_TOKENS: int(usage.get("output_tokens") or 0),
        semconv.CACHE_READ_TOKENS: cache_read,
        semconv.CACHE_CREATION_TOKENS: cache_creation,
    }
