"""基盤どうしの約束を、ほかのリポジトリが読める JSON Schema に書き出す（#415。ADR 0066）。

約束の正本は contracts/ の型（Pydantic）。ここからリポジトリの contracts/ に書き出す。
Reading Room は書き出したファイルの写しを持ち、Evertome を import せずに確かめる。
書き出しが型と合っているかはテスト（tests/contracts/test_release_manifest_schema.py・
test_telemetry_contract.py）が見る。約束 2「記録の形」（spans.jsonl の 1 行。#502）も書き出す。
"""

import json
from pathlib import Path
from typing import Any

from evertome.contracts.delivery import RELEASE_SCHEMA_VERSION, release_manifest_json_schema
from evertome.contracts.telemetry import SPAN_RECORD_SCHEMA_VERSION, span_record_json_schema

REPOSITORY = Path(__file__).resolve().parents[3]  # evertome のフォルダ
CONTRACTS_DIR = REPOSITORY / "contracts"
RELEASE_MANIFEST_SCHEMA_PATH = (
    CONTRACTS_DIR / f"release-manifest.v{RELEASE_SCHEMA_VERSION}.schema.json"
)
SPAN_RECORD_SCHEMA_PATH = CONTRACTS_DIR / f"span-record.v{SPAN_RECORD_SCHEMA_VERSION}.schema.json"


def render_json_schema(schema: dict[str, Any]) -> str:
    """書き出す文字列（差が読みやすいよう、キーの順をそろえて字下げする）。"""
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def contract_schemas() -> list[tuple[Path, str]]:
    """書き出す約束の JSON Schema（置き場と中身）。"""
    return [
        (RELEASE_MANIFEST_SCHEMA_PATH, render_json_schema(release_manifest_json_schema())),
        (SPAN_RECORD_SCHEMA_PATH, render_json_schema(span_record_json_schema())),
    ]


def write_contract_schemas(check: bool) -> int:
    """書き出す。check なら書かずに、差があれば 1 を返す。"""
    if check:
        stale = [
            path
            for path, rendered in contract_schemas()
            if (path.read_text(encoding="utf-8") if path.exists() else "") != rendered
        ]
        for path in stale:
            print(
                f"{path} が型と合っていません。"
                "uv run evertome contract-schemas で書き出してください"
            )
        if stale:
            return 1
        print("約束の JSON Schema は今の型と合っています")
        return 0
    for path, rendered in contract_schemas():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rendered, encoding="utf-8")
        print(f"書きました：{path}")
    return 0
