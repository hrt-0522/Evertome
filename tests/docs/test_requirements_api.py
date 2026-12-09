"""機能の要件（docs/product/requirements.md）と API の操作が対応しているか（#226）。

requirements.md の 4 節「API の操作から要件を引く」の表に、api/openapi.json の
すべての操作（operation_id）が載っていること、表の操作がすべて openapi.json に
あることを確かめる。操作を足して要件の書き忘れが残らないようにする。
"""

import json
import re
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
REQUIREMENTS = REPOSITORY / "docs" / "product" / "requirements.md"
OPENAPI = REPOSITORY / "api" / "openapi.json"
TABLE_HEADING = "## 4. API の操作から要件を引く"
OPERATION = re.compile(r"`([a-z][a-z0-9_]*)`")
REQUIREMENT_NUMBER = re.compile(r"FR-[A-Z]{2}-\d{2}")


def api_operation_ids() -> set[str]:
    document = json.loads(OPENAPI.read_text(encoding="utf-8"))
    return {
        operation["operationId"]
        for path_item in document["paths"].values()
        for operation in path_item.values()
    }


def operation_table_rows() -> list[str]:
    text = REQUIREMENTS.read_text(encoding="utf-8")
    assert TABLE_HEADING in text, f"requirements.md に「{TABLE_HEADING}」がない"
    section = text.split(TABLE_HEADING, 1)[1].split("\n## ", 1)[0]
    return [line for line in section.splitlines() if line.startswith("| `")]


def operations_in_table() -> set[str]:
    operations: set[str] = set()
    for row in operation_table_rows():
        operation_cell = row.strip("|").split("|")[0]
        operations.update(OPERATION.findall(operation_cell))
    return operations


def test_every_api_operation_has_a_requirement() -> None:
    missing = sorted(api_operation_ids() - operations_in_table())
    assert not missing, (
        f"requirements.md の 4 節に載っていない API の操作：{missing}。"
        "当たる要件を 3 節に書き、4 節の表に足す"
    )


def test_table_names_only_existing_operations() -> None:
    unknown = sorted(operations_in_table() - api_operation_ids())
    assert not unknown, f"requirements.md の 4 節にあるが openapi.json にない操作：{unknown}"


def test_every_row_points_to_a_defined_requirement() -> None:
    text = REQUIREMENTS.read_text(encoding="utf-8")
    defined = set(re.findall(r"^\| (FR-[A-Z]{2}-\d{2}) \|", text, flags=re.MULTILINE))
    for row in operation_table_rows():
        requirement_cell = row.strip("|").split("|")[1]
        named = set(REQUIREMENT_NUMBER.findall(requirement_cell))
        assert named, f"要件の番号がない行：{row}"
        assert named <= defined, f"3 節にない要件の番号：{sorted(named - defined)}"
