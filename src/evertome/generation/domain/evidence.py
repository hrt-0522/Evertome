"""生成物の実測とモデル呼び出しを照合するための指紋。"""

import hashlib
import json
from typing import Any


def fingerprint(value: Any) -> str:
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()
    return hashlib.sha256(data).hexdigest()


def invocation(source: str, prompt: str, result: Any) -> dict[str, str]:
    return {
        "evertome.agent.source": source,
        "evertome.agent.input_sha256": fingerprint(prompt),
        "evertome.agent.output_sha256": fingerprint(result),
    }
