from evertome.contracts import telemetry as semconv
from evertome.generation.adapters.claude.usage import usage_attributes


def test_usage_attributes_include_cache_in_input():
    attributes = usage_attributes(
        {
            "input_tokens": 16,
            "cache_read_input_tokens": 630648,
            "cache_creation_input_tokens": 131836,
            "output_tokens": 16045,
        }
    )
    assert attributes[semconv.INPUT_TOKENS] == 762500
    assert attributes[semconv.OUTPUT_TOKENS] == 16045
