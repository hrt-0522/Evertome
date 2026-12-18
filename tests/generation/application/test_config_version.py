"""本の設定のバージョンを今のコードと本の設定から作り、一度だけ残す（#512）。"""

import json

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.config_version import current_config, record_config
from evertome.generation.domain.models import PRODUCTION


def test_the_version_follows_the_models_of_the_book(book):
    services = open_book(book)
    production = current_config(services)
    assert production.models == PRODUCTION.as_dict()
    services.meta.update(experiment=True, model_lineup="writers-sonnet")
    experiment = current_config(services)
    assert experiment.models["writer"] == "claude-sonnet-5-5"
    assert experiment.version != production.version


def test_the_snapshot_holds_every_role_and_the_limits(book):
    snapshot = current_config(open_book(book))
    names = {role["name"] for role in snapshot.roles}
    assert {"planner_outline", "writer", "content_reviewer", "finisher", "revision_judge"} <= names
    assert snapshot.limits["max_attempts"] >= 1
    assert len(snapshot.instructions) == 12


def test_the_document_is_kept_once_beside_the_books(book):
    services = open_book(book)
    snapshot = record_config(services)
    path = book.parent / ".config-versions" / f"{snapshot.version}.json"
    assert json.loads(path.read_text(encoding="utf-8")) == snapshot.document()
    written = path.stat().st_mtime_ns
    assert record_config(services).version == snapshot.version
    assert path.stat().st_mtime_ns == written  # 同じバージョンは書き直さない


def test_config_distinguishes_effort_and_preserves_unknown_version(book):
    from evertome.generation.domain.models import Candidate, Choice, freeze_models

    services = open_book(book)
    candidates = (
        Candidate(
            "codex", "available", "id", latest=True, efforts=("low", "high"), roles=("writer",)
        ),
    )

    def snapshot(effort):
        models = freeze_models(
            "production", {"writer": Choice("codex", "available", effort=effort)}, candidates
        )
        services.meta.update(experiment=True, model_snapshot=models)
        return record_config(services)

    low = snapshot("low")
    high = snapshot("high")
    assert low.version != high.version
    assert high.book["role_models"]["writer"]["version"] is None
    assert high.book["role_models"]["writer"]["choice"]["policy"] == "latest"
