"""修正フェーズの直すループ：作り物のセッションで、採用した修正項目を直すまでを通す。"""

import dataclasses
import shutil
from pathlib import Path

from book_fixtures import write_two_chapter_book

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import book_app, make_runner, open_book
from evertome.generation.application.app import (
    REVISE_GRAPH,
    WRITE_GRAPH,
    has_accepted_revisions,
    has_revision_work,
    next_graph,
    respond,
)
from evertome.generation.application.revisions import (
    citation_key_conflicts,
    import_check_candidates,
)
from evertome.generation.domain.layout import BookPaths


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
    # 区切りごとに本のバージョンを記録する（#86）：設計書の確定、章の合格、修正項目を直したこと
    messages = [entry.message for entry in open_book(book).versioning.entries()]
    assert messages[0] == f"修正項目 {item.id}：直した：1.1 の説明が短い"
    # 計画のときは記録がまだなかったので、それまでの本と一緒に 1 件目になる
    assert messages[-1] == "これまでの本をバージョンの記録に入れる（設計書 v001 を確定する）"
    assert any(message.startswith("ch01（") and "合格" in message for message in messages)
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
    silent = store.add("finish", ["ch02"], "用語の定義が章で違う（判断を返さない）")
    assert not has_accepted_revisions(open_book(book)) and has_revision_work(open_book(book))

    report = await run_graph(book, REVISE_GRAPH)
    assert report.status == "completed"
    # 振り分け役が直し方を決めたものは、そのまま直すループが直す
    fixed = store.find(decided.id)
    assert fixed.status == "fixed" and fixed.judged
    assert fixed.request == "ch01 を本文に合わせて直す（作り物）"
    # 判断が返ってこなかったものは、人に聞かず、届いた頼み方のまま採用して直す（#52）
    adopted = store.find(silent.id)
    assert adopted.status == "fixed" and adopted.judged and not adopted.ask
    assert any("届いた頼み方のまま" in entry.note for entry in adopted.history)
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


# ---- 章を書き直す項目（#41 の ②） ------------------------------------------------


async def test_rewrite_item_rewrites_only_that_chapter_with_the_chapter_attempt(book, run_plan):
    """修正のフェーズの中で、実行フェーズと同じ章の試行を、その章だけ動かす。

    執筆と 2 つの検査と関門。本全体の仕上げはやり直さない。
    """
    paths = await written_book(book, run_plan)
    services = open_book(book)
    before = services.progress.progress().find("ch02")
    untouched = paths.draft_path("ch01").stat().st_mtime_ns
    item = services.revisions.add(
        "human", ["ch02"], "2 章の構成を変えたい", request="節 2.1 を厚くする", kind="rewrite"
    )

    report = await run_graph(book, REVISE_GRAPH)
    assert (report.status, report.outcome) == ("completed", "fixed")
    fixed = services.revisions.find(item.id)
    assert (fixed.status, fixed.attempts) == ("fixed", 1)
    chapter = open_book(book).progress.progress().find("ch02")
    assert (chapter.status, chapter.attempts) == ("passed", before.attempts + 1)
    assert item.id in chapter.note
    # 章の試行の記録は、実行フェーズと同じ置き場（write/rounds/<章>/<試行>-<周>/）
    attempt_dir = paths.rounds_dir("ch02") / f"{before.attempts + 1}-1"
    assert (attempt_dir / "writer.json").exists()
    assert not paths.revision_rounds_dir(item.id).exists()  # 直す役は動かない
    assert paths.draft_path("ch01").stat().st_mtime_ns == untouched  # ほかの章は書かない
    assert next_graph(open_book(book)) == REVISE_GRAPH  # 実行や仕上げには戻らない


async def test_rewrite_that_never_passes_becomes_needs_human_and_restores_the_chapter(
    book, run_plan
):
    paths = await written_book(book, run_plan)
    services = open_book(book)
    original = paths.draft_path("ch02").read_text(encoding="utf-8")
    item = services.revisions.add(
        "human", ["ch02"], "書き直せない（作り物の執筆役が壊す）", kind="rewrite"
    )

    report = await run_graph(book, REVISE_GRAPH)
    assert report.outcome == "set_aside"
    result = services.revisions.find(item.id)
    assert result.status == "needs_human"
    assert paths.draft_path("ch02").read_text(encoding="utf-8") == original  # 書き直す前に戻す
    assert open_book(book).progress.progress().find("ch02").status == "passed"  # 章は前のまま
    # 1 回目の試行のあとは章を戻さず、2 回目はその続きから書き直した（#115）
    messages = [entry.message for entry in open_book(book).versioning.entries()]
    assert messages[1] == f"修正項目 {item.id}：ch02 の書き直しを次の試行で続ける：{item.problem}"
    assert messages[0].startswith(f"修正項目 {item.id}：要確認（ch02 は戻した）")
    assert result.rewrite_base_attempt is None

    # 人が採用に戻すと、試行の上限を数え直す（1 試行で要確認に戻らない）
    services.revisions.set_status(item.id, "accepted")
    assert services.revisions.find(item.id).attempts == 0


def test_the_writer_gets_the_rewrite_reason_first(tmp_path):
    from types import SimpleNamespace

    from evertome.generation.application.phases.write.roles import previous_results

    write_two_chapter_book(tmp_path)
    context = SimpleNamespace(
        project_root=tmp_path,
        services=open_book(tmp_path),
        context={"chapter_id": "ch02", "attempt": 3, "round": 1, "rewrite_reason": "構成を変える"},
    )
    assert previous_results(context) == {"reopen_reason": "構成を変える"}
    # 同じ修正項目の前の試行の続きなら、前の試行の指摘も渡し、原稿を土台にさせる（#115）
    context.context["rewrite_continues"] = True
    continued = previous_results(context)
    assert continued["reopen_reason"] == "構成を変える"
    assert "一から書き直さず" in continued["note"]
    assert {"content", "citations", "verify"} <= set(continued)


async def test_rewrite_item_on_the_cover_writes_the_cover_with_the_cover_attempt(book, run_plan):
    """実行が終わった本に、修正項目で表紙の本文を書かせる（#80）。"""
    paths = await written_book(book, run_plan)
    services = open_book(book)
    # 実行が終わったあとで表紙の本文を消し、表紙を書く工程がなかった本と同じにする
    shutil.rmtree(paths.chapter_dir("index"))
    shutil.rmtree(paths.rounds_dir("index"))
    item = services.revisions.add("human", ["index"], "表紙の本文がない", kind="rewrite")

    report = await run_graph(book, REVISE_GRAPH)
    assert (report.status, report.outcome) == ("completed", "fixed")
    assert services.revisions.find(item.id).status == "fixed"
    cover = open_book(book).progress.progress().cover
    assert cover.status == "passed"
    assert item.id in cover.note
    index = (paths.site_dir / "index.html").read_text(encoding="utf-8")
    assert ">0.2" in index and '<img src="images/fig-00-01_' in index


async def test_revision_does_not_retry_generated_answer_defect(book, run_plan):
    paths = await written_book(book, run_plan)
    before = paths.draft_path("ch01").read_bytes()
    store = open_book(book).revisions
    item = store.add("human", ["ch01"], "1.1 の説明が短い", request="1 段落足す")

    def reviewer(options, prompt, services):
        output = respond(options, prompt, services)
        if options.output_format["schema"]["title"] == "RevisionContentReview":
            output["errors"] = [
                dict(
                    location="1.1",
                    problem="【組立】答えを先に表示",
                    reason="解答の重複",
                    fix="出力側を直す",
                )
            ]
        return output

    app = dataclasses.replace(book_app(book, REVISE_GRAPH), simulation_responder=reviewer)
    await make_runner(app, simulate=True, simulate_step=0).start(REVISE_GRAPH, {})
    saved = store.find(item.id)
    assert (saved.status, saved.attempts) == ("needs_human", 1)
    assert "【組立】" in saved.history[-1].note
    assert not (paths.revision_rounds_dir(item.id) / "1-2").exists()
    assert paths.draft_path("ch01").read_bytes() == before
