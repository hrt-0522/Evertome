"""仕上げフェーズ：作り物のセッションで、レビューから報告と人の確認までを通す。"""

import dataclasses
from pathlib import Path

import pytest

from evertome.common.files import read_json, write_json_atomic
from evertome.entrypoints.api.schemas.finish import FinishView
from evertome.entrypoints.bootstrap import book_app, make_runner, open_book
from evertome.generation.application.app import (
    FINISH_GRAPH,
    REVISE_GRAPH,
    WRITE_GRAPH,
    next_graph,
    respond,
)
from evertome.generation.application.books import finish_view
from evertome.generation.application.phases.finish.nodes import (
    batches_of,
    finisher_path,
    record_batch,
)
from evertome.generation.domain.layout import BookPaths


async def run_graph(root: Path, graph: str):
    app = dataclasses.replace(book_app(root, graph), simulation_responder=respond)
    runner = make_runner(app, simulate=True, simulate_step=0)
    return await runner.start(graph, {})


async def written_book(root: Path, run_plan) -> BookPaths:
    paths = BookPaths(root)
    write_json_atomic(paths.meta_path, {"name": "本", "simulate": True})
    await run_plan(root)
    assert (await run_graph(root, WRITE_GRAPH)).outcome == "written"
    return paths


async def test_finish_reviews_fixes_and_hands_over_to_the_revise_phase(book, run_plan):
    paths = await written_book(book, run_plan)
    assert next_graph(open_book(book)) == FINISH_GRAPH  # 全章を書き終えたら、次は仕上げ

    report = await run_graph(book, FINISH_GRAPH)
    # 仕上げはエージェントの動きが終わったら終わり。人に返さず、修正のフェーズに入る（#41）
    assert (report.status, report.outcome) == ("completed", "finished")
    assert open_book(paths.root).finish.state()["status"] == "completed"
    assert open_book(paths.root).finish.completed()
    assert next_graph(open_book(book)) == REVISE_GRAPH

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
    item = open_book(paths.root).revisions.find(result["human_items"][0])
    assert (item.source, item.status, item.pages) == ("finish", "candidate", ["ch01", "ch02"])
    # 部ごとのレビューが書き出した決めごとは台帳の候補になり、自動で振り分けられる。
    # 原稿とぶつからない事実の決めごとは、人に聞かずに決定になる
    ledger = open_book(paths.root).ledger
    from_finish = [entry for entry in ledger.all_entries() if entry.decided_in == "仕上げ"]
    assert from_finish and result["ledger"]["candidates"] == len(from_finish)
    assert all(entry.status == "decided" for entry in from_finish)
    assert result["ledger_candidates"] == 0


async def test_a_book_left_awaiting_the_human_counts_as_finished(book, run_plan):
    """前の作りで「あなたの確認待ち」のまま止まっている本も、仕上げ済みとして修正に入る。"""
    paths = await written_book(book, run_plan)
    write_json_atomic(paths.finish_state_path, {"status": "awaiting_human"})
    assert open_book(paths.root).finish.completed()
    assert next_graph(open_book(book)) == REVISE_GRAPH


def test_a_book_never_finished_is_not_completed(tmp_path):
    assert not open_book(tmp_path).finish.completed()


def test_findings_are_split_into_batches_per_review_and_unreported_ones_stay_undone(
    tmp_path, monkeypatch
):
    monkeypatch.setattr("evertome.generation.application.phases.finish.nodes.BATCH_SIZE", 2)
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


async def test_fixes_that_need_code_changes_go_to_the_revise_phase(book, run_plan):
    """仕上げ役は code/ を直せない。本文の側だけを直して、コードとずれさせない。"""
    paths = await written_book(book, run_plan)
    prompts = []

    def finding(problem, touches_code):
        return dict(
            kind="表記",
            pages=["ch01"],
            location="1.1",
            problem=problem,
            fix="そろえる",
            touches_code=touches_code,
        )

    def agent(options, prompt, services):
        title = options.output_format["schema"]["title"]
        data = respond(options, prompt, services)
        if title == "PartConsistencyReview" and data["findings"]:
            data["findings"] = [finding("出力の文字の揺れ", True), finding("本文の揺れ", False)]
        elif title == "FinisherReport":
            prompts.append(prompt)
            data["results"] = [
                {**result, "done": False, "needs_code": True} for result in data["results"]
            ]
        return data

    app = dataclasses.replace(book_app(book, FINISH_GRAPH), simulation_responder=agent)
    await make_runner(app, simulate=True, simulate_step=0).start(FINISH_GRAPH, {})
    assert "本文の揺れ" in prompts[0] and "出力の文字の揺れ" not in prompts[0]
    result = read_json(paths.finish_report_path)
    # 本物の仕上げの報告が、画面に出せる形のまま
    FinishView.of(finish_view(open_book(book)))
    revisions = open_book(book).revisions
    problems = [revisions.find(item).problem for item in result["human_items"]]
    assert "［1.1］出力の文字の揺れ" in problems and "［1.1］本文の揺れ" in problems


@pytest.mark.parametrize("lost", ["session", "report"])
async def test_findings_nobody_looked_at_go_to_the_revise_phase(book, run_plan, lost):
    """セッションが落ちた束と、報告になかった指摘は、修正で直す。判断して残したものは回さない（#769）。"""
    paths = await written_book(book, run_plan)

    def agent(options, prompt, services):
        title = options.output_format["schema"]["title"]
        data = respond(options, prompt, services)
        if title == "PartConsistencyReview" and data["findings"]:
            data["findings"] = [
                dict(kind="表記", pages=["ch01"], location="1.1", problem=text, fix="そろえる")
                for text in ("見ていない揺れ", "わざと残した揺れ")
            ]
        elif title == "FinisherReport":
            if lost == "session":
                return None  # 形の合わない返事が続くと、束ごと飛ばす
            data["results"] = [
                {**result, "done": False, "note": "意味が変わる"} for result in data["results"][1:]
            ]
        return data

    app = dataclasses.replace(book_app(book, FINISH_GRAPH), simulation_responder=agent)
    await make_runner(app, simulate=True, simulate_step=0).start(FINISH_GRAPH, {})
    result = read_json(paths.finish_report_path)
    FinishView.of(finish_view(open_book(book)))
    revisions = open_book(book).revisions
    problems = [revisions.find(item).problem for item in result["human_items"]]
    assert "［1.1］見ていない揺れ" in problems
    assert ("［1.1］わざと残した揺れ" in problems) is (lost == "session")
