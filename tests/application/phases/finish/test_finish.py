"""仕上げフェーズ：作り物のセッションで、レビューから報告と人の確認までを通す。"""

import dataclasses
from pathlib import Path

import pytest

from textbook_creator.adapters.storage.finish import (
    complete,
    finish_completed,
    finish_state,
    reopen_chapters,
)
from textbook_creator.adapters.storage.ledger import Ledger
from textbook_creator.adapters.storage.progress import WriteStore
from textbook_creator.adapters.storage.revisions import RevisionStore
from textbook_creator.application.app import (
    FINISH_GRAPH,
    REVISE_GRAPH,
    WRITE_GRAPH,
    make_app,
    next_graph,
    respond,
)
from textbook_creator.application.phases.finish.nodes import batches_of, finisher_path, record_batch
from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.layout import BookPaths
from textbook_creator.entrypoints.bootstrap import make_runner


async def run_graph(root: Path, graph: str):
    app = dataclasses.replace(make_app(root, graph), simulation_responder=respond)
    runner = make_runner(app, simulate=True, simulate_step=0)
    return await runner.start(graph, {})


async def written_book(root: Path, run_plan) -> BookPaths:
    paths = BookPaths(root)
    write_json_atomic(paths.meta_path, {"name": "本", "simulate": True})
    await run_plan(root)
    assert (await run_graph(root, WRITE_GRAPH)).outcome == "written"
    return paths


async def test_finish_reviews_fixes_and_waits_for_the_human(book, run_plan):
    paths = await written_book(book, run_plan)
    assert next_graph(book) == FINISH_GRAPH  # 全章を書き終えたら、次は仕上げ

    report = await run_graph(book, FINISH_GRAPH)
    assert (report.status, report.outcome) == ("completed", "awaiting_human")
    assert finish_state(paths)["status"] == "awaiting_human"
    assert next_graph(book) == FINISH_GRAPH  # 人が完成にするまでは仕上げのまま

    result = read_json(paths.finish_report_path)
    names = [review["name"] for review in result["reviews"]]
    assert names[-1] == "zz-cross" and any(name.endswith("-text") for name in names)
    # 表記の指摘は仕上げエージェントが直し、差分が残る
    assert [finding["kind"] for finding in result["automatic"]] == ["表記"]
    assert result["finisher"]["results"][0]["done"] is True
    # 直す指摘はレビューごとの束に分け、束ごとに別のセッションで直す
    findings = read_json(paths.finish_dir / "findings.json")
    assert len(result["finisher"]["batches"]) == len(findings["batches"]) >= 1
    assert "仕上げで表記をそろえた段落" in paths.draft_path("ch01").read_text(encoding="utf-8")
    assert "仕上げで表記をそろえた段落" in (paths.finish_dir / "changes.diff").read_text(
        encoding="utf-8"
    )
    assert result["checks"]["problems"] == []
    # 章をまたぐ食い違いは直さず、修正項目の候補にする
    item = RevisionStore(paths).find(result["human_items"][0])
    assert (item.source, item.status, item.pages) == ("finish", "candidate", ["ch01", "ch02"])
    # 部ごとのレビューが書き出した決めごとは台帳の候補になり、自動で振り分けられる。
    # 原稿とぶつからない（使ってはいけない言い方がない）ものは、人に聞かずに決定になる
    ledger = Ledger(paths)
    from_finish = [entry for entry in ledger.all_entries() if entry.decided_in == "仕上げ"]
    assert from_finish and result["ledger"]["candidates"] == len(from_finish)
    assert all(entry.status == "decided" for entry in from_finish)
    assert result["ledger_candidates"] == 0

    complete(paths, "通して読んだ")
    assert finish_completed(paths)
    assert next_graph(book) == REVISE_GRAPH  # 完成のあとは修正


async def test_reopened_chapters_go_back_to_the_execution_phase(book, run_plan):
    paths = await written_book(book, run_plan)
    await run_graph(book, FINISH_GRAPH)
    with pytest.raises(ValueError):
        reopen_chapters(paths, ["ch99"], "知らない章")
    with pytest.raises(ValueError):
        reopen_chapters(paths, ["ch02"], " ")

    reopen_chapters(paths, ["ch02"], "2.1 の定義を 1.1 にそろえる")
    chapter = WriteStore(paths).progress().find("ch02")
    assert (chapter.status, chapter.attempts) == ("todo", 0)
    assert "2.1 の定義を 1.1 にそろえる" in chapter.note
    assert finish_state(paths) == {}
    assert next_graph(book) == WRITE_GRAPH  # 戻した章を書いてから、もう一度仕上げる


def test_complete_needs_a_finish_report(tmp_path):
    with pytest.raises(ValueError):
        complete(BookPaths(tmp_path))


def test_findings_are_split_into_batches_per_review_and_unreported_ones_stay_undone(
    tmp_path, monkeypatch
):
    monkeypatch.setattr("textbook_creator.application.phases.finish.nodes.BATCH_SIZE", 2)
    findings = [
        {"番号": number, "review": review}
        for number, review in enumerate(["p1-text", "p1-text", "p1-text", "p1-figures"])
    ]
    assert batches_of(findings) == [[0, 1], [2], [3]]

    paths = BookPaths(tmp_path)
    write_json_atomic(finisher_path(paths), {"summary": "", "batches": [], "results": []})
    counts = record_batch(
        paths,
        findings[:2],
        "0 を直した",
        [
            {"finding": 0, "done": True, "note": "直して Grep で確かめた"},
            {"finding": 9, "done": True, "note": "渡していない番号は捨てる"},
        ],
    )
    assert counts == {"done": 1, "total": 2}
    data = read_json(finisher_path(paths))
    assert [(result["finding"], result["done"]) for result in data["results"]] == [
        (0, True),
        (1, False),
    ]
    assert data["results"][1]["note"] == "仕上げエージェントの報告になかった"
