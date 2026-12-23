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


def plan_review_key(plan: dict[str, Any]) -> str:
    """承認の呼び出しを対象の計画・親版・担当の実行周に結び付ける。"""
    return fingerprint(
        {
            key: plan.get(key)
            for key in (
                "run",
                "round",
                "parent",
                "requirements",
                "outline",
                "parts",
                "outline_round",
                "detail_runs",
            )
        }
    )
