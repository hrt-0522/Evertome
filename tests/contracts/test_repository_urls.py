"""約束と観測の名前の URL は、改名したリポジトリ（hrt-0522/evertome）を指す（ADR 0075・#446）。"""

import json
from pathlib import Path

from evertome.contracts import telemetry as semconv
from evertome.contracts.delivery import release_manifest_json_schema
from evertome.delivery.application import telemetry as delivery_telemetry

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


OLD_REPOSITORY_NAMES = ("hrt-0522/textbook-creator", "dev/textbook_creator")
RENAME_ADR = 75  # 改名を決めた ADR は古い名前を書く


def is_history(path: Path) -> bool:
    """経緯を書いた文書（ADR 0075 まで・history.md）は書き換えない（ADR 0075）。"""
    if path.name == "history.md":
        return True
    if path.parent.name == "adr" and path.name[:4].isdigit():
        return int(path.name[:4]) <= RENAME_ADR
    return False


def test_current_documents_use_the_renamed_repository_and_folder():
    documents = [
        REPOSITORY / "README.md",
        REPOSITORY / "scripts" / "next_adr_number.py",
        *(REPOSITORY / "docs").rglob("*.md"),
    ]
    stale = [
        f"{path.relative_to(REPOSITORY)}: {line.strip()}"
        for path in documents
        if not is_history(path)
        for line in path.read_text(encoding="utf-8").splitlines()
        # フォルダを動かす手順（mv の行）だけは古い名前を書く
        if not line.startswith("mv ") and any(name in line.lower() for name in OLD_REPOSITORY_NAMES)
    ]
    assert stale == []
