"""要確認の章を待っていた修正項目は、章が直ったら採用に戻す（#708）。"""

from generation.application.test_review_returns import failed_book, run

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.app import automatic_revision, respond
from evertome.generation.application.revisions import release_held_items
from evertome.generation.domain.revisions import is_held


async def test_items_waiting_for_a_chapter_come_back_when_it_passes(book, run_plan):
    s, _, _ = await failed_book(book, run_plan, ["【設計】1.1 の条件が逆"])
    waiting = s.revisions.add("finish", ["ch01", "ch02"], "言い方の揺れ")
    s.revisions.set_status(waiting.id, "accepted")
    failed = s.revisions.add("finish", ["ch02"], "直らなかった項目")
    s.revisions.finish(failed.id, False, "直っていない", 1)
    s.finish.mark_completed()
    await run(book, "revise", respond)
    assert s.revisions.find(waiting.id).status == "needs_human"
    automatic_revision(s)
    assert s.revisions.find(waiting.id).status == "needs_human"  # 章はまだ直っていない

    progress = s.progress.progress()
    assert progress
    progress.find("ch01").status = "passed"
    s.progress.save_progress(progress)
    assert automatic_revision(s)
    item = s.revisions.find(waiting.id)
    assert (item.status, item.attempts) == ("accepted", 0)
    assert s.revisions.find(failed.id).status == "needs_human"  # 人の判断を待つ項目は戻さない


async def test_an_item_across_chapters_is_checked_again_after_the_replan(book, run_plan):
    """章をまたぐ項目も、章が設計から直ったら 1 回だけ確かめ直す（#783）。"""
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, {"name": "再検査", "simulate": True})
    await run_plan(book)
    assert (await run(book, "write", respond)).outcome == "written"
    s.finish.mark_completed()
    item = s.revisions.add("human", ["ch01", "ch02"], "ファイル名を中身の分かる名前に")

    def design_is_old(options, prompt, services):
        data = respond(options, prompt, services)
        if options.output_format["schema"]["title"] == "RevisionContentReview":
            wrong = {"problem": "【設計】名前が古い", "location": "ch01 1.1"}
            data["errors"] = [{**wrong, "reason": "設計", "fix": "設計を直す"}]
        return data

    await run(book, "revise", design_is_old)
    assert s.revisions.find(item.id).status == "needs_human"
    assert is_held(s.revisions.find(item.id))  # 章が直るのを待っている
    release_held_items(s)
    assert s.revisions.find(item.id).status == "needs_human"  # 1 章はまだ直っていない

    def chapter_passed():
        progress = s.progress.progress()
        progress.find("ch01").status = "passed"
        s.progress.save_progress(progress)

    chapter_passed()
    assert release_held_items(s) == [item.id]
    await run(book, "revise", design_is_old)
    chapter_passed()
    assert release_held_items(s) == []  # 同じ理由で回り続けない
    assert s.revisions.find(item.id).status == "needs_human"
