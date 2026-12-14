"""設定のバージョン（約束 1。結果を左右する設定の指紋。#512）。"""

from evertome.generation.domain.config_version import ConfigSnapshot


def snapshot(**overrides) -> ConfigSnapshot:
    values = {
        "models": {"writer": "claude-opus-5-5", "planner": "claude-opus-5-5"},
        "instructions": "0123456789ab",
        "limits": {"max_attempts": 2, "rounds_per_attempt": 2},
        "roles": [{"name": "writer", "allowed_tools": ["Read"]}],
        "book": {"verify_code": False},
    }
    return ConfigSnapshot(**(values | overrides))


def test_the_same_settings_give_the_same_version_whatever_the_order():
    first = snapshot()
    second = snapshot(models={"planner": "claude-opus-5-5", "writer": "claude-opus-5-5"})
    assert first.version == second.version
    assert len(first.version) == 12
    assert all(char in "0123456789abcdef" for char in first.version)


def test_any_setting_that_changes_the_result_changes_the_version():
    base = snapshot().version
    assert (
        snapshot(models={"writer": "claude-sonnet-5-5", "planner": "claude-opus-5-5"}).version
        != base
    )
    assert snapshot(instructions="ba9876543210").version != base
    assert snapshot(limits={"max_attempts": 3, "rounds_per_attempt": 2}).version != base
    assert snapshot(roles=[{"name": "writer", "allowed_tools": ["Read", "Write"]}]).version != base
    assert snapshot(book={"verify_code": True}).version != base


def test_the_document_is_what_the_version_is_made_from():
    document = snapshot().document()
    assert document["schema"] == 1
    assert set(document) == {"schema", "models", "instructions", "limits", "roles", "book"}
    assert ConfigSnapshot.from_document(document).version == snapshot().version
