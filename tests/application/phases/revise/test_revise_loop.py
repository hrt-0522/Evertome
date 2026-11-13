"""修正フェーズの直すループ：作り物のセッションで、採用した修正項目を直すまでを通す。"""

import dataclasses
from pathlib import Path

from textbook_creator.application.app import (
    REVISE_GRAPH,
    WRITE_GRAPH,
    has_accepted_revisions,
    has_revision_work,
    next_graph,
    respond,
)
from textbook_creator.application.revisions import citation_key_conflicts, import_check_candidates
from textbook_creator.common.files import write_json_atomic
from textbook_creator.domain.layout import BookPaths
from textbook_creator.entrypoints.bootstrap import book_app, make_runner, open_book


async def run_graph(root: Path, graph: str):
    app = dataclasses.replace(book_app(root, graph), simulation_responder=respond)
    runner = make_runner(app, simulate=True, simulate_step=0)
    return await runner.start(graph, {})


async def written_book(root: Path, run_plan) -> BookPaths:
    """作り物の本を、計画から全章合格まで書き、人が完成にしたことにする（修正は完成のあと）。"""
    paths = BookPaths(root)
    write_json_atomic(paths.meta_path, {"name": "本", "simulate": True})
    await run_plan(root)
    report = await run_graph(root, WRITE_GRAPH)
    assert report.outcome == "written"
    write_json_atomic(paths.finish_state_path, {"status": "completed"})
    return paths


async def test_accepted_item_is_fixed_and_rounds_are_recorded(book, run_plan):
    paths = await written_book(book, run_plan)
    store = open_book(paths.root).revisions
    assert next_graph(open_book(book)) == REVISE_GRAPH  # 完成のあとは修正のフェーズ
    assert not has_accepted_revisions(open_book(book))
    item = store.add("human", ["ch01"], "1.1 の説明が短い", request="1 段落足す")
    assert has_accepted_revisions(open_book(book))

    report = await run_graph(book, REVISE_GRAPH)
    assert (report.status, report.outcome) == ("completed", "fixed")
    fixed = store.find(item.id)
    assert (fixed.status, fixed.attempts) == ("fixed", 1)
    assert f"修正項目 {item.id}" in paths.draft_path("ch01").read_text(encoding="utf-8")
    rounds_dir = paths.revision_rounds_dir(item.id)
    assert (rounds_dir / "baseline.json").exists()
    assert {path.name for path in (rounds_dir / "1-1").iterdir()} >= {
        "before",
        "changes.diff",
        "fixer.json",
        "content.json",
        "citations.json",
    }
    assert f"修正項目 {item.id}" in paths.page_path("ch01").read_text(encoding="utf-8")
    assert not has_accepted_revisions(open_book(book))  # 直したら、もう直す項目はない
    # 直す役が返した決めごとは、台帳の候補になって自動で振り分けられる
    # （原稿とぶつからないものは、人に聞かずに決定になる）
    ledger = open_book(paths.root).ledger
    from_revise = [entry for entry in ledger.all_entries() if entry.decided_in.startswith("修正")]
    assert [(entry.decided_in, entry.status) for entry in from_revise] == [
        (f"修正 {item.id}", "decided")
    ]


async def test_unfixed_item_becomes_needs_human_and_the_draft_is_restored(book, run_plan):
    paths = await written_book(book, run_plan)
    original = paths.draft_path("ch02").read_text(encoding="utf-8")
    store = open_book(paths.root).revisions
    item = store.add(
        "human", ["ch02"], "直せない指摘", request="直らない（作り物の検査が通さない）"
    )

    report = await run_graph(book, REVISE_GRAPH)
    assert report.outcome == "set_aside"
    result = store.find(item.id)
    assert (result.status, result.attempts) == ("needs_human", 2)
    assert "まだ直っていない" in result.history[-1].note
    # 確かめていない直しは残さない
    assert paths.draft_path("ch02").read_text(encoding="utf-8") == original

    # 人がやり直しに戻すと、また直すループの対象になる
    store.set_status(item.id, "accepted")
    assert has_accepted_revisions(open_book(book))


async def test_check_item_is_fixed_only_when_the_check_no_longer_finds_it(book, run_plan):
    paths = await written_book(book, run_plan)
    references = paths.references_path("ch02")
    text = references.read_text(encoding="utf-8")
    references.write_text(
        text.replace("https://example.com/simulated", "https://example.com/other"), encoding="utf-8"
    )
    assert list(citation_key_conflicts(paths)) == ["SIM-REF"]

    store = open_book(paths.root).revisions
    candidates = import_check_candidates(open_book(paths.root))
    conflict = next(item for item in candidates if "SIM-REF" in item.problem)
    # 機械の検査で見つかったものは、人に聞かずに採用になる
    assert conflict.status == "accepted" and has_accepted_revisions(open_book(book))

    report = await run_graph(book, REVISE_GRAPH)
    assert report.outcome == "fixed"
    assert store.find(conflict.id).status == "fixed"
    assert citation_key_conflicts(paths) == {}


async def test_judge_decides_finish_candidates_before_fixing(book, run_plan):
    paths = await written_book(book, run_plan)
    store = open_book(paths.root).revisions
    decided = store.add("finish", ["ch01"], "図と本文の数字が食い違う", request="人が判断する")
    asked = store.add("finish", ["ch02"], "用語の定義が章で違う（著者が決める）")
    assert not has_accepted_revisions(open_book(book)) and has_revision_work(open_book(book))

    report = await run_graph(book, REVISE_GRAPH)
    assert report.status == "completed"
    # 振り分け役が直し方を決めたものは、そのまま直すループが直す
    fixed = store.find(decided.id)
    assert fixed.status == "fixed" and fixed.judged
    assert fixed.request == "ch01 を本文に合わせて直す（作り物）"
    # 著者が決めるものは、問いを付けて候補に残す
    left = store.find(asked.id)
    assert (left.status, left.judged) == ("candidate", True) and left.ask
    assert not has_revision_work(open_book(book))
    judged = list((paths.revise_dir / "judgments").glob("*.json"))
    assert len(judged) == 1


async def test_each_run_rechecks_and_declines_check_items_that_are_gone(book, run_plan):
    paths = await written_book(book, run_plan)
    store = open_book(paths.root).revisions
    gone = store.add("check", ["ch01"], "もう出てこない誤り")
    report = await run_graph(book, REVISE_GRAPH)
    assert report.status == "completed"
    assert store.find(gone.id).status == "declined"
