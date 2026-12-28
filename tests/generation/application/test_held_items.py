"""要確認の章を待っていた修正項目は、章が直ったら採用に戻す（#708）。"""

from generation.application.test_review_returns import failed_book, run

from evertome.generation.application.app import automatic_revision, respond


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
