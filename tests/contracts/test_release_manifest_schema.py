"""約束 5 の JSON Schema（contracts/release-manifest.v1.schema.json）の契約テスト（#415）。

Reading Room は textbook-creator を import しないので、この JSON Schema の写しで説明書きを確かめる
（ADR 0066）。ここでは、書き出したファイルが型と合っていること、型が作る説明書きが JSON Schema に
通ること、型が受け付けないものを JSON Schema も受け付けないことを守る。
"""

import json
from pathlib import Path

import jsonschema
import pytest

from textbook_creator.contracts.delivery import (
    RELEASE_SCHEMA_VERSION,
    manifest_bytes,
    release_manifest_json_schema,
)
from textbook_creator.entrypoints.contract_schemas import (
    RELEASE_MANIFEST_SCHEMA_PATH,
    render_json_schema,
)

from .test_delivery_contract import build, make_site


def validator() -> jsonschema.Draft202012Validator:
    schema = json.loads(RELEASE_MANIFEST_SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(
        schema, format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER
    )


def manifest_json(tmp_path: Path) -> dict:
    manifest = build(make_site(tmp_path), tmp_path / "release.tar")
    return json.loads(manifest_bytes(manifest))


def test_schema_file_matches_the_type() -> None:
    assert RELEASE_MANIFEST_SCHEMA_PATH.read_text(encoding="utf-8") == render_json_schema(
        release_manifest_json_schema()
    ), "contracts/ の JSON Schema が型と合っていません。uv run textbook contract-schemas で書き出す"


def test_file_name_carries_the_contract_version() -> None:
    expected = f"release-manifest.v{RELEASE_SCHEMA_VERSION}.schema.json"
    assert RELEASE_MANIFEST_SCHEMA_PATH.name == expected


def test_manifest_from_the_type_passes_the_schema(tmp_path: Path) -> None:
    validator().validate(manifest_json(tmp_path))


@pytest.mark.parametrize(
    "spoil",
    [
        lambda data: data.update(unknown="x"),
        lambda data: data.update(schema_version="2"),
        lambda data: data.update(release_id="not-a-hash"),
        lambda data: data["book"].update(slug="Not A Slug"),
        lambda data: data.update(files=[]),
        lambda data: data["files"][0].pop("sha256"),
        lambda data: data.update(built_at="yesterday"),
    ],
)
def test_schema_rejects_what_the_type_rejects(tmp_path: Path, spoil) -> None:
    data = manifest_json(tmp_path)
    spoil(data)
    assert not validator().is_valid(data)
