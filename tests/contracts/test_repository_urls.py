"""約束と観測の名前の URL は、改名したリポジトリ（hrt-0522/evertome）を指す（ADR 0075・#446）。"""

import json
from pathlib import Path

from evertome.contracts.delivery import release_manifest_json_schema
from evertome.delivery.application import telemetry as delivery_telemetry
from evertome.workflow.tracing import semconv

REPOSITORY = Path(__file__).resolve().parents[2]
BASE = "https://github.com/hrt-0522/evertome/"


def test_release_manifest_schema_id_points_to_evertome():
    assert release_manifest_json_schema()["$id"].startswith(BASE + "contracts/")


def test_written_schema_file_matches():
    written = json.loads(
        (REPOSITORY / "contracts" / "release-manifest.v1.schema.json").read_text(encoding="utf-8")
    )
    assert written["$id"] == BASE + "contracts/release-manifest.v1.schema.json"


def test_telemetry_schema_urls_point_to_evertome():
    assert semconv.SCHEMA_URL.startswith(BASE + "schemas/graphloop/")
    assert delivery_telemetry.SCHEMA_URL.startswith(BASE + "schemas/delivery/")
