"""API の約束（api/openapi.json）と、その決まり（docs/design/api.md。#143）。

Spectral（CI の api ジョブ）が型・失敗の形・operation_id の決まりを見る。ここでは、
- 書き出した api/openapi.json が今のコードと合っているか
- Spectral の「型を付けていない操作」の一覧（api/spectral.json の overrides）に、
  もう型の付いた操作が残っていないか
- 失敗が Problem Details の形で返るか
を確かめる。
"""

import json
import re

from textbook_creator.entrypoints.api.schemas.common import FREE_FORM_SCHEMAS
from textbook_creator.entrypoints.openapi_document import (
    OPENAPI_PATH,
    openapi_document,
    render_openapi,
)

from .conftest import TOKEN

SPECTRAL_PATH = OPENAPI_PATH.parent / "spectral.json"
METHODS = ("get", "put", "post", "delete", "patch")


def test_openapi_file_matches_the_code():
    assert OPENAPI_PATH.read_text(encoding="utf-8") == render_openapi(openapi_document()), (
        "api/openapi.json がコードと合っていません。uv run textbook openapi で書き出してください"
    )


def test_operation_ids_are_unique_snake_case(client):
    """operation_id は関数の名前（CLI のコマンド名・MCP の道具の名前の元）。重ねない。"""
    document = client.app.openapi()
    ids = [op["operationId"] for item in document["paths"].values() for op in item.values()]
    assert len(ids) == len(set(ids))
    assert all(re.fullmatch(r"[a-z][a-z0-9_]*", operation_id) for operation_id in ids)
    assert "create_book" in ids and "list_runs" in ids


def is_named(schema: dict) -> bool:
    """components の型（$ref）か、その配列か（Spectral の typed-json-response と同じ見方）。"""
    if "$ref" in schema:
        return True
    return schema.get("type") == "array" and "$ref" in schema.get("items", {})


def untyped_rules(operation: dict) -> set[str]:
    """その操作が破っている型の決まり（typed-json-request・typed-json-response）。"""
    broken = set()
    body = operation.get("requestBody", {}).get("content", {}).get("application/json")
    if body is not None and "$ref" not in body.get("schema", {}):
        broken.add("typed-json-request")
    for status, response in operation.get("responses", {}).items():
        content = response.get("content", {}).get("application/json")
        if status.startswith("2") and content is not None and not is_named(content["schema"]):
            broken.add("typed-json-response")
    return broken


def pointer_to_operation(pointer: str) -> tuple[str, str]:
    """openapi.json#/paths/~1api~1v1~1books/get → ("/api/v1/books", "get")"""
    _, fragment = pointer.split("#/paths/", 1)
    escaped_path, method = fragment.rsplit("/", 1)
    path = escaped_path.replace("%7B", "{").replace("%7D", "}")
    return path.replace("~1", "/").replace("~0", "~"), method


def test_untyped_list_has_only_operations_that_are_still_untyped():
    """型を付けたら、api/spectral.json の overrides から消す（一覧は短くなる一方にする）。"""
    document = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    ruleset = json.loads(SPECTRAL_PATH.read_text(encoding="utf-8"))
    stale = []
    for override in ruleset.get("overrides", []):
        for pointer in override["files"]:
            path, method = pointer_to_operation(pointer)
            operation = document["paths"].get(path, {}).get(method)
            if operation is None:
                stale.append(f"{method.upper()} {path}：もうない操作")
                continue
            for rule in override["rules"]:
                if rule not in untyped_rules(operation):
                    stale.append(f"{method.upper()} {path}：{rule} はもう守っている")
    assert not stale, "api/spectral.json の overrides から消してください：\n" + "\n".join(stale)


def test_untyped_list_never_grows():
    """新しい操作は、はじめから型を付ける。一覧は増やさない（型を付けたら、この数も下げる）。"""
    ruleset = json.loads(SPECTRAL_PATH.read_text(encoding="utf-8"))
    assert len(ruleset.get("overrides", [])) <= 0


def untyped_places(schema: dict, components: dict, where: str, seen: set[str]) -> list[str]:
    """型の中で「何でも通る」ところ（{}、additionalProperties: true、項目のない object）。

    自由な形と決めた型（schemas/common.py の FREE_FORM_SCHEMAS）の中は見ない。
    """
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        if name in FREE_FORM_SCHEMAS or name in seen:
            return []
        seen.add(name)
        return untyped_places(components[name], components, name, seen)
    if not schema:
        return [f"{where}：型がない"]
    places = []
    if schema.get("additionalProperties") is True:
        places.append(f"{where}：additionalProperties が何でも通る")
    if schema.get("type") == "object" and "properties" not in schema:
        if not isinstance(schema.get("additionalProperties"), dict):
            places.append(f"{where}：項目のない object")
    for name, child in schema.get("properties", {}).items():
        places += untyped_places(child, components, f"{where}.{name}", seen)
    for key in ("items", "additionalProperties"):
        if isinstance(schema.get(key), dict):
            places += untyped_places(schema[key], components, f"{where}[]", seen)
    for key in ("anyOf", "oneOf", "allOf"):
        for child in schema.get(key, []):
            places += untyped_places(child, components, where, seen)
    return places


def test_typed_operations_have_no_free_form_parts_inside():
    """型を付けた操作は、中の項目まで型がある（dict[str, Any] を中に隠さない）。

    Spectral は答えの外側が名前の付いた型かだけを見るので、中はここで確かめる。
    """
    document = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    ruleset = json.loads(SPECTRAL_PATH.read_text(encoding="utf-8"))
    untyped = {
        pointer_to_operation(pointer)
        for override in ruleset.get("overrides", [])
        for pointer in override["files"]
    }
    components = document["components"]["schemas"]
    problems = []
    for path, item in document["paths"].items():
        for method, operation in item.items():
            if (path, method) in untyped:
                continue
            schemas = [
                content["schema"]
                for response in operation.get("responses", {}).values()
                for content in response.get("content", {}).values()
            ]
            body = operation.get("requestBody", {}).get("content", {})
            schemas += [content["schema"] for content in body.values()]
            for schema in schemas:
                for place in untyped_places(schema, components, f"{method.upper()} {path}", set()):
                    problems.append(place)
    assert not problems, "\n".join(sorted(set(problems)))


def test_unknown_book_is_a_problem(client):
    response = client.get("/api/v1/books/nothing")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 404
    assert body["code"] == "not_found"
    assert body["title"] == "Not Found"
    assert "nothing" in body["detail"]


def test_validation_error_is_a_problem(client):
    response = client.post(
        "/api/v1/books", json={"simulate": True}, headers={"Authorization": f"Bearer {TOKEN}"}
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_failed"
    assert body["errors"][0]["loc"][-1] == "name"


def test_missing_key_is_a_problem(client):
    response = client.post("/api/v1/books", json={"name": "x"}, headers={"Authorization": ""})
    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"
    assert response.headers["WWW-Authenticate"].startswith("Bearer")


def test_other_host_is_a_problem(client):
    response = client.get("/api/v1/books", headers={"Host": "evil.example:8765"})
    assert response.status_code == 421
    assert response.json()["code"] == "misdirected_request"


def test_every_operation_documents_problem_responses():
    document = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    for path, item in document["paths"].items():
        for method, operation in item.items():
            for status in ("4XX", "5XX"):
                content = operation["responses"][status]["content"]
                assert list(content) == ["application/problem+json"], (method, path)


def referenced_schemas(node: object, schemas: dict, seen: set[str]) -> set[str]:
    """node から $ref でたどれる components の型の名前（たどった先もたどる）。"""
    if isinstance(node, dict):
        reference = node.get("$ref")
        if isinstance(reference, str) and reference.startswith("#/components/schemas/"):
            name = reference.rsplit("/", 1)[1]
            if name not in seen:
                seen.add(name)
                referenced_schemas(schemas[name], schemas, seen)
        for value in node.values():
            referenced_schemas(value, schemas, seen)
    elif isinstance(node, list):
        for value in node:
            referenced_schemas(value, schemas, seen)
    return seen


def test_response_schemas_require_every_defaulted_field():
    """答えにだけ出る型は、既定値のある項目もいつも返すので必須と約束する（#366）。

    要求に出る型は、既定値のある項目を送らなくてよいので除く。既定値が null の項目は、
    なければ省く（Problem Details の errors など）ので除く。
    """
    document = openapi_document()
    schemas = document["components"]["schemas"]
    in_requests: set[str] = set()
    in_responses: set[str] = set()
    for item in document["paths"].values():
        for method, operation in item.items():
            if method not in METHODS:
                continue
            referenced_schemas(operation.get("requestBody", {}), schemas, in_requests)
            referenced_schemas(operation.get("responses", {}), schemas, in_responses)
    missing = [
        f"{name}.{field}"
        for name in sorted(in_responses - in_requests)
        for field, spec in schemas[name].get("properties", {}).items()
        if spec.get("default") is not None and field not in schemas[name].get("required", [])
    ]
    assert not missing, f"答えの型で、既定値のある項目が必須になっていません：{missing}"
