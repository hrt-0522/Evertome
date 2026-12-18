"""本ごとのモデルの組み合わせ（#521）。本番の本は今の表のまま、実験の本だけ書く役を替えられる。"""

import pytest

from evertome.generation.domain.book import BookMeta
from evertome.generation.domain.models import (
    FABLE,
    HAIKU,
    LINEUPS,
    OPUS,
    PRODUCTION,
    PRODUCTION_LINEUP,
    SONNET,
    WRITING_ROLES,
    RoleModels,
    resolve_models,
)


def test_a_production_book_uses_the_production_table():
    models = resolve_models(BookMeta())
    assert models == PRODUCTION
    assert models["writer"] == OPUS and models["finisher"] == SONNET
    assert models["research"] == SONNET and models["external_grader"] == OPUS


def test_a_production_book_never_changes_models_even_if_the_file_names_a_lineup():
    """本番の本の品質を下げない（ADR 0003）。手で book.json を書き換えても production のまま。"""
    assert resolve_models(BookMeta(model_lineup="writers-haiku")) == PRODUCTION


@pytest.mark.parametrize(
    ("lineup", "model"),
    [
        ("writers-opus", OPUS),
        ("writers-sonnet", SONNET),
        ("writers-haiku", HAIKU),
        ("writers-fable", FABLE),
    ],
)
def test_an_experiment_book_changes_only_the_writing_roles(lineup, model):
    models = resolve_models(BookMeta(experiment=True, model_lineup=lineup))
    for role in WRITING_ROLES:
        assert models[role] == model
    # 物差し（検査役・採点役）と、書くこと以外の役は今のまま（比べる物差しを固定する）
    for role, production_model in PRODUCTION.as_dict().items():
        if role not in WRITING_ROLES:
            assert models[role] == production_model, role


def test_writing_roles_are_planning_writing_and_finishing():
    assert WRITING_ROLES == ("planner", "writer", "finisher")


def test_an_experiment_book_may_use_the_production_lineup():
    assert resolve_models(BookMeta(experiment=True)) == PRODUCTION


def test_an_unknown_lineup_is_refused():
    with pytest.raises(ValueError, match="組み合わせ"):
        resolve_models(BookMeta(experiment=True, model_lineup="writers-gpt"))


def test_lineups_have_a_description_and_production_comes_first():
    assert next(iter(LINEUPS)) == PRODUCTION_LINEUP
    assert all(lineup.description for lineup in LINEUPS.values())


def test_role_models_is_frozen_and_reads_as_a_plain_dict():
    models = resolve_models(BookMeta(experiment=True, model_lineup="writers-sonnet"))
    assert isinstance(models, RoleModels)
    assert models.as_dict()["writer"] == SONNET
    assert hash(models) == hash(
        resolve_models(BookMeta(experiment=True, model_lineup="writers-sonnet"))
    )
    with pytest.raises(KeyError):
        models["no_such_role"]


def test_only_verified_candidates_resolve():
    from evertome.generation.domain.models import Candidate, Choice, resolve_choice

    candidates = (
        Candidate("claude", "sonnet", "old", "v1"),
        Candidate("claude", "sonnet", "current", latest=True),
        Candidate("codex", "family", "available", latest=True, efforts=("high",)),
    )
    latest = resolve_choice(Choice("claude", "sonnet"), candidates)
    assert latest.model_id == "current" and latest.version is None
    assert resolve_choice(Choice("claude", "sonnet", "fixed", "v1"), candidates).model_id == "old"
    assert (
        resolve_choice(Choice("codex", "family", effort="high"), candidates).model_id == "available"
    )
    for choice in (
        Choice("codex", "other"),
        Choice("claude", "sonnet", effort="high"),
        Choice("claude", "sonnet", "fixed"),
        Choice("claude", "sonnet", version="v1"),
    ):
        with pytest.raises(ValueError, match="候補"):
            resolve_choice(choice, candidates)


def test_snapshot_is_experiment_only():
    from evertome.generation.domain.models import Candidate, Choice, freeze_models

    choices = {"writer": Choice("claude", "sonnet"), "content_reviewer": Choice("codex", "x")}
    catalog = (
        Candidate("claude", "sonnet", "s", latest=True, roles=("writer",)),
        Candidate("codex", "x", "c", latest=True, roles=("content_reviewer",)),
    )
    snapshot = freeze_models("writers-haiku", choices, catalog)
    book = BookMeta(experiment=True, model_lineup="writers-haiku", model_snapshot=snapshot)
    models = resolve_models(BookMeta.model_validate_json(book.model_dump_json()))
    assert models["writer"] == "s" and models["content_reviewer"] == "c"
    assert models["planner"] == HAIKU
    assert resolve_models(BookMeta(model_snapshot=snapshot)) == PRODUCTION
    for role in ("typo", "planner"):
        with pytest.raises(ValueError, match=role):
            freeze_models("production", {role: choices["content_reviewer"]}, catalog)
