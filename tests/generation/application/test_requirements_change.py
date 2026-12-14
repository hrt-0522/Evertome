"""要件書を変えたら影響を見積もり、人が選ぶまで計画に戻らない（#62、#47 の D1）。"""

from dataclasses import replace

import pytest
from book_fixtures import REQUIREMENTS, write_two_chapter_book

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.claude.dialog import ClaudeDialog
from evertome.generation.adapters.claude.session import SessionOutcome
from evertome.generation.application import requirements_change
from evertome.generation.application.app import PLAN_GRAPH, next_graph
from evertome.generation.application.requirements_change import ChangeError


def changed_book(tmp_path):
    """設計書をバージョン 1 で作り、要件書のバージョン 2 を確定した本。"""
    paths = write_two_chapter_book(tmp_path)
    services = open_book(paths.root)
    services.intake.commit(REQUIREMENTS)
    services.intake.commit({**REQUIREMENTS, "in_scope": ["ループ", "道具", "評価", "MCP"]})
    return paths


def fake_session(output, calls, status="ok"):
    async def run(prompt, options, log_path):
        calls.append((prompt, options))
        return SessionOutcome(
            status=status,
            log_path=log_path,
            started_at="2026-11-18T00:00:00.000+00:00",
            ended_at="2026-11-18T00:00:01.000+00:00",
            structured_output=output,
        )

    return run


def test_a_change_without_a_record_still_replans(tmp_path):
    paths = changed_book(tmp_path)
    assert requirements_change.needs_assessment(open_book(paths.root))
    assert next_graph(open_book(paths.root)) == PLAN_GRAPH  # この PR より前に確定したバージョン


async def test_assessed_change_waits_for_the_human_then_replans(tmp_path):
    paths = changed_book(tmp_path)
    services = open_book(paths.root)
    await requirements_change.assess(services, simulate=True)
    change = requirements_change.latest_change(services)
    assert change["status"] == "assessed" and change["version"] == 2 and change["previous"] == 1
    assert change["scope"] in ("partial", "whole") and change["reason"]
    assert [entry["chapter_id"] for entry in change["rewrite"]] == ["ch01"]
    assert next_graph(open_book(paths.root)) != PLAN_GRAPH  # 選ぶまでは計画に戻らない

    requirements_change.decide(services, "whole")
    assert requirements_change.latest_change(services)["decision"] == "whole"
    assert next_graph(open_book(paths.root)) == PLAN_GRAPH


async def test_assessor_reads_only_and_sees_both_versions(tmp_path):
    paths = changed_book(tmp_path)
    calls = []
    output = {
        "scope": "partial",
        "reason": "範囲に MCP が増えた",
        "rewrite": [{"chapter_id": "ch02", "reason": "道具の章で MCP を扱う"}],
        "new_chapters": [],
        "other": [],
    }
    services = replace(open_book(paths.root), dialog=ClaudeDialog(fake_session(output, calls)))
    await requirements_change.assess(services, simulate=False)

    prompt, options = calls[0]
    assert options.allowed_tools == ["Read", "Glob", "Grep"]
    assert "MCP" in prompt and "バージョン 1" in prompt and "バージョン 2" in prompt
    assert "ch02（第 2 章、部 p1）" in prompt
    change = requirements_change.latest_change(services)
    assert change["rewrite"] == [{"chapter_id": "ch02", "reason": "道具の章で MCP を扱う"}]


async def test_failed_assessment_can_still_replan(tmp_path):
    paths = changed_book(tmp_path)
    services = replace(
        open_book(paths.root), dialog=ClaudeDialog(fake_session(None, [], status="error"))
    )
    with pytest.raises(RuntimeError):
        await requirements_change.assess(services, simulate=False)
    change = requirements_change.latest_change(services)
    assert change["status"] == "failed" and change["error"]
    assert next_graph(open_book(paths.root)) != PLAN_GRAPH
    with pytest.raises(ChangeError):
        requirements_change.decide(services, "partial")  # 見積もれていないと一部は直せない
    requirements_change.decide(services, "whole")
    assert next_graph(open_book(paths.root)) == PLAN_GRAPH


def test_no_assessment_before_the_first_design(tmp_path):
    services = open_book(tmp_path)
    services.intake.commit(REQUIREMENTS)
    assert not requirements_change.needs_assessment(services)
