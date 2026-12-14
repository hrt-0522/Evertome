"""要件の変更で「一部を直す」：設計書の該当部分と章だけを直す（#64、#47 の D2）。"""

from dataclasses import replace

import pytest
from book_fixtures import REQUIREMENTS, write_text, write_two_chapter_book

from evertome.common.files import read_json, write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.claude.dialog import ClaudeDialog
from evertome.generation.adapters.claude.session import SessionOutcome
from evertome.generation.application import partial_update, requirements_change
from evertome.generation.application.app import WRITE_GRAPH, next_graph
from evertome.generation.application.phases.write.nodes import build_progress
from evertome.generation.domain.design import chapter_numbers

NEW_CHAPTER = {
    "title": "MCP",
    "part_id": "p1",
    "after": "ch01",
    "scope": "MCP で道具をつなぐ",
    "reason": "範囲に MCP が増えた",
}


def detail(chapter_id, number):
    return {
        "chapter_id": chapter_id,
        "sections": [{"id": f"{number}.1", "title": "節", "points": ["書くこと"]}],
        "figures": [],
        "code": [],
        "acceptance": ["読める"],
    }


def chosen_book(tmp_path, rewrite=("ch01",), new_chapters=(NEW_CHAPTER,), other=()):
    """2 章を書き終えた本で、要件書をバージョン 2 に変え、一部を直すを選んだところ。"""
    paths = write_two_chapter_book(tmp_path)
    design_path = paths.design_dir / "v001.json"
    design = read_json(design_path)
    design["parts"] = [{"part_id": "p1", "chapters": [detail("ch01", 1), detail("ch02", 2)]}]
    write_json_atomic(design_path, design)
    write_text(
        paths.draft_path("ch02"),
        '<h2 id="s2-1">2.1　節</h2><p>図 2-1 を見る。</p>'
        "<figure><figcaption>図 2-1：例</figcaption></figure>",
    )
    write_text(paths.draft_path("ch01"), '<h2 id="s1-1">1.1　節</h2><p>第 2 章で扱う。</p>')
    services = open_book(paths.root)
    progress = build_progress(design, "v001", None)
    for chapter in progress.chapters:
        chapter.status, chapter.attempts = "passed", 1
    services.progress.save_progress(progress)
    services.intake.commit(REQUIREMENTS)
    services.intake.commit({**REQUIREMENTS, "in_scope": ["ループ", "道具", "評価", "MCP"]})
    write_json_atomic(
        requirements_change.record_path(services, 2),
        {
            "version": 2,
            "previous": 1,
            "status": "assessed",
            "decision": "",
            "scope": "partial",
            "reason": "MCP が増えた",
            "rewrite": [{"chapter_id": chapter, "reason": "MCP に触れる"} for chapter in rewrite],
            "new_chapters": list(new_chapters),
            "other": list(other),
        },
    )
    requirements_change.decide(services, "partial")
    return paths


def fake_session(output, calls):
    async def run(prompt, options, log_path):
        calls.append((prompt, options))
        return SessionOutcome(
            status="ok",
            log_path=log_path,
            started_at="2026-11-18T00:00:00.000+00:00",
            ended_at="2026-11-18T00:00:01.000+00:00",
            structured_output=output,
        )

    return run


def test_new_chapter_is_inserted_after_the_given_chapter(tmp_path):
    paths = chosen_book(tmp_path)
    design = read_json(paths.design_dir / "v001.json")
    outline, added = partial_update.insert_chapters(design["outline"], [NEW_CHAPTER])
    assert added == {"MCP": "ch03"}
    assert chapter_numbers(outline) == {"ch01": 1, "ch03": 2, "ch02": 3}
    parts = partial_update.renumber_sections(design["parts"], design["outline"], outline)
    ch02 = parts[0]["chapters"][1]
    assert ch02["chapter_id"] == "ch02" and ch02["sections"][0]["id"] == "3.1"


async def test_partial_update_makes_a_new_design_and_revision_items(tmp_path):
    paths = chosen_book(tmp_path, other=("付録 A を消す",))
    services = open_book(paths.root)
    summary = await partial_update.update(services, simulate=True)

    design = services.plan.latest_design()
    assert design["version"] == 2 and design["requirements_version"] == 2
    assert chapter_numbers(design["outline"]) == {"ch01": 1, "ch03": 2, "ch02": 3}
    details = {d["chapter_id"]: d for part in design["parts"] for d in part["chapters"]}
    assert details["ch03"]["sections"][0]["id"].startswith("2.")
    assert details["ch02"]["sections"][0]["id"] == "3.1"
    assert requirements_change.latest_change(services) is None  # 設計書に入った
    change = read_json(requirements_change.record_path(services, 2))
    assert change["status"] == "applied" and change["design_version"] == 2

    progress = {chapter.id: chapter for chapter in services.progress.progress().chapters}
    assert (progress["ch01"].status, progress["ch02"].status) == ("passed", "passed")
    assert progress["ch03"].status == "todo"
    assert next_graph(open_book(paths.root)) == WRITE_GRAPH  # 足した章だけを書く
    # 実行のフェーズが読み直しても、ch01・ch02 は書き直されない
    rebuilt = build_progress(design, "v002", services.progress.progress())
    assert {c.id: c.status for c in rebuilt.chapters}["ch02"] == "passed"

    items = services.revisions.items()
    rewrite = [item for item in items if item.kind == "rewrite"]
    assert [(item.pages, item.status) for item in rewrite] == [(["ch01"], "accepted")]
    renumber = [item for item in items if "新しい番号" in item.request]
    assert sorted(page for item in renumber for page in item.pages) == ["ch02"]
    assert "第 2 章 → 第 3 章" in renumber[0].request
    others = [item for item in items if "付録 A を消す" in item.problem]
    assert [item.status for item in others] == ["candidate"]
    assert summary["added_chapters"] == ["ch03"]


async def test_planner_gets_only_the_target_chapters_and_reads_only(tmp_path):
    paths = chosen_book(tmp_path)
    calls = []
    output = {"chapters": [detail("ch01", 1), detail("ch03", 2)]}
    services = replace(open_book(paths.root), dialog=ClaudeDialog(fake_session(output, calls)))
    await partial_update.update(services, simulate=False)
    prompt, options = calls[0]
    assert options.allowed_tools == ["Read", "Glob", "Grep"]
    assert "### ch03（第 2 章）" in prompt and "### ch01（第 1 章）" in prompt
    assert "### ch02" not in prompt  # 番号がずれただけの章は作らせない


async def test_bad_details_fail_and_keep_the_design(tmp_path):
    paths = chosen_book(tmp_path)
    output = {"chapters": [detail("ch01", 1), detail("ch03", 7)]}  # 第 2 章なのに 7.1
    services = replace(open_book(paths.root), dialog=ClaudeDialog(fake_session(output, [])))
    with pytest.raises(partial_update.UpdateError):
        await partial_update.update(services, simulate=False)
    assert services.plan.latest_design()["version"] == 1
    change = read_json(requirements_change.record_path(services, 2))
    assert change["status"] == "apply_failed" and "7.1" in change["error"]
    assert services.revisions.items() == []
