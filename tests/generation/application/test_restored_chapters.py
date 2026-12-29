"""道具が原稿を戻した・直した章も、人が触っていなければ、道具が直ったあとでやり直す（#752）。"""

import pytest
from generation.application.test_review_returns import failed_book, run

from evertome.generation.application import review_returns
from evertome.generation.application.app import respond, starting_graph

STALE = "合わない指紋"


@pytest.fixture
async def held(book, run_plan):
    """本文の指摘が残って要確認で止まり、ほかの仕上げは済んだ本。"""
    s, _, agent = await failed_book(book, run_plan, ["本文の不足"], repeat=True)
    s.finish.mark_completed()
    assert chapter(s).status == "needs_human" and chapter(s).review_return["state"] == "held"
    return s, agent


def chapter(s):
    return s.progress.progress().find("ch01")


def new_tool(monkeypatch):
    for name in ("TOOL", "tool_digest"):
        monkeypatch.setattr(
            review_returns, name, "直した道具" if name == "TOOL" else lambda: "直した道具"
        )


async def test_a_failed_rewrite_leaves_the_chapter_retryable(book, held, monkeypatch):
    held, agent = held
    draft = held.paths.draft_path("ch01")
    before = draft.read_text()

    def failing(options, prompt, services):
        if options.output_format["schema"]["title"] == "WriterReport":
            draft.write_text(draft.read_text() + "<!--合格しない書き直し-->")
        return agent(options, prompt, services)

    item = held.revisions.add("human", ["ch01"], "構成を変える", kind="rewrite")
    await run(book, "revise", failing)
    assert held.revisions.find(item.id).status == "needs_human" and draft.read_text() == before
    assert chapter(held).review_return["materials"] == review_returns.stamp(held, "ch01")
    assert starting_graph(held) == "revise"  # 道具が同じなら、同じ結果になるのでやり直さない
    new_tool(monkeypatch)
    assert starting_graph(held) == "write"


async def test_a_small_fix_leaves_the_chapter_retryable(book, held, monkeypatch):
    held, agent = held
    item = held.revisions.add("human", ["ch01"], "言い方の揺れ")
    before = held.paths.draft_path("ch01").read_text()

    def fixer(options, prompt, services):
        if options.output_format["schema"]["title"] == "RevisionFixerReport":
            held.paths.draft_path("ch01").write_text(before + "<!--直した-->")
        # 直す項目の検査は合格し、章の書き直しだけがまた落ちる
        reply = respond if "言い方の揺れ" in prompt else agent
        return reply(options, prompt, services)

    await run(book, "revise", fixer)
    assert held.revisions.find(item.id).status == "fixed"
    assert held.paths.draft_path("ch01").read_text() != before
    assert chapter(held).status == "needs_human"
    new_tool(monkeypatch)
    assert starting_graph(held) == "write"


async def test_an_old_record_is_matched_by_content(held, monkeypatch):
    """前の道具が指紋を取り直さずに残した記録。書く前の写しと中身が同じなら、人の手直しではない。"""
    held, _ = held
    draft = held.paths.draft_path("ch01")
    copies = sorted(held.paths.rounds_dir("ch01").glob("*/before"))
    copy = copies[-1] / draft.relative_to(held.paths.root)
    draft.write_text(copy.read_text())
    progress = held.progress.progress()
    progress.find("ch01").review_return["materials"] = STALE
    held.progress.save_progress(progress)
    new_tool(monkeypatch)
    assert starting_graph(held) == "write"

    draft.write_text(draft.read_text() + "<!--手で直した-->")
    assert starting_graph(held) == "revise"
