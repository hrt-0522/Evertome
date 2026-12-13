"""API を手で試す要求の集まり（api/bruno/。Bruno）の、操作ごとの要求を作る（#156）。

元は api/openapi.json。

使い方：python3 scripts/build_bruno_collection.py
（API を変えて `uv run evertome openapi` で約束を書き出し直したら、続けてこれも回す）

作るのは api/bruno/operations/ の下だけ。流れの例（flows/）・環境（environments/）・
集まりの設定（collection.bru）は手で書き、ここでは触らない。
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

REPOSITORY = Path(__file__).resolve().parents[1]
OPENAPI_PATH = REPOSITORY / "api" / "openapi.json"
COLLECTION = REPOSITORY / "api" / "bruno"
METHODS = ("get", "post", "put", "patch", "delete")
API_PREFIX = "/api/v1"


def folder_of(path: str) -> str:
    """資源ごとのフォルダ。本の中の資源は books/<資源>、それ以外は最初の区切り。"""
    segments = [segment for segment in path.removeprefix(API_PREFIX).split("/") if segment]
    names = [re.split(r"[:]", segment)[0] for segment in segments if not segment.startswith("{")]
    if not names:
        return "root"
    if names[0] == "books" and len(names) > 1:
        return f"books/{names[1]}"
    return names[0]


def variable_name(parameter: str) -> str:
    """book_id → bookId（環境の変数の名前）。"""
    head, *rest = parameter.split("_")
    return head + "".join(part.capitalize() for part in rest)


def resolve(schema: dict[str, Any], document: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        schema = document["components"]["schemas"][name]
    return schema


def example_of(schema: dict[str, Any], document: dict[str, Any], depth: int = 0) -> Any:
    """要求の本文の見本。必須の項目だけを、型に合う空の値で埋める（中身は人が書き換える）。"""
    schema = resolve(schema, document)
    if "default" in schema:
        return schema["default"]
    if "enum" in schema:
        return schema["enum"][0]
    for key in ("anyOf", "oneOf"):
        if key in schema:
            choices = [
                item for item in schema[key] if resolve(item, document).get("type") != "null"
            ]
            return example_of(choices[0], document, depth) if choices else None
    kind = schema.get("type")
    if kind == "object" or "properties" in schema:
        if depth > 4:
            return {}
        properties = schema.get("properties", {})
        return {
            name: example_of(properties[name], document, depth + 1)
            for name in schema.get("required", [])
            if name in properties
        }
    return {"array": [], "string": "", "integer": 0, "number": 0, "boolean": False}.get(
        str(kind), None
    )


def block(name: str, lines: list[str]) -> str:
    return f"{name} {{\n" + "".join(f"  {line}\n" for line in lines) + "}\n"


def request_file(
    method: str, path: str, operation: dict[str, Any], sequence: int, document: dict[str, Any]
) -> str:
    url = "{{baseUrl}}" + re.sub(r"\{([^}]+)\}", r":\1", path)
    parameters = operation.get("parameters", [])
    body_schema = (
        operation.get("requestBody", {})
        .get("content", {})
        .get("application/json", {})
        .get("schema")
    )
    parts = [
        block(
            "meta",
            [
                f"name: {operation.get('summary') or operation['operationId']}",
                "type: http",
                f"seq: {sequence}",
            ],
        ),
        block(
            method,
            [f"url: {url}", f"body: {'json' if body_schema else 'none'}", "auth: inherit"],
        ),
    ]
    path_parameters = [item["name"] for item in parameters if item["in"] == "path"]
    if path_parameters:
        parts.append(
            block(
                "params:path",
                [f"{name}: {{{{{variable_name(name)}}}}}" for name in path_parameters],
            )
        )
    query = [item["name"] for item in parameters if item["in"] == "query"]
    if query:
        # 任意の絞り込みは、使うときに ~ を外す（Bruno の「使わない」印）
        parts.append(block("params:query", [f"~{name}: " for name in query]))
    headers = [item["name"] for item in parameters if item["in"] == "header"]
    if headers:
        parts.append(
            block(
                "headers",
                [
                    f"{name}: {{{{etag}}}}" if name.lower() == "if-match" else f"~{name}: "
                    for name in headers
                ],
            )
        )
    if body_schema:
        text = json.dumps(example_of(body_schema, document), ensure_ascii=False, indent=2)
        parts.append(block("body:json", text.splitlines()))
    description = (operation.get("description") or "").strip()
    scope = operation.get("x-required-scope")
    docs = description.splitlines() + (["", f"範囲：{scope}"] if scope and scope != "none" else [])
    if docs:
        parts.append(block("docs", docs))
    return "\n".join(parts)


def build(document: dict[str, Any]) -> dict[str, str]:
    """集まりの中の相対パス → 中身。操作の名前（operationId）をファイル名にする。"""
    files: dict[str, str] = {}
    sequences: dict[str, int] = {}
    for path, item in document["paths"].items():
        for method, operation in item.items():
            if method not in METHODS:
                continue
            folder = folder_of(path)
            sequences[folder] = sequences.get(folder, 0) + 1
            name = f"operations/{folder}/{operation['operationId']}.bru"
            files[name] = request_file(method, path, operation, sequences[folder], document)
    return files


def main() -> int:
    document = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    target = COLLECTION / "operations"
    if target.exists():
        shutil.rmtree(target)
    for name, text in build(document).items():
        destination = COLLECTION / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
    print(f"書きました：{target.relative_to(REPOSITORY)}（{len(build(document))} 件）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
