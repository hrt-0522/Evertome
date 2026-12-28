"""計画をやり直したら、台帳の計画の項目を新しい設計に合わせる（ADR 0129）。"""

from typing import Any, cast

from generation.application.test_review_returns import failed_book, run

from evertome.generation.application import review_returns
from evertome.generation.application.app import following, next_graph, starting_graph
from evertome.generation.application.supervisor import Supervisor
from evertome.generation.domain.book import Book
from evertome.generation.domain.ledger import LedgerEntry, follow_plan, initial_entries

OUTLINE = {
    "glossary": [dict(term="配列", definition="並び", first_chapter="ch01")],
    "conventions": ["です・ます で書く", "古い題の資料を使う"],
}


def test_plan_entries_follow_the_new_design():
    entries = initial_entries(OUTLINE)
    for number, entry in enumerate(entries, 1):
        entry.id = f"L{number:03d}"
    chapter = LedgerEntry(kind="数値", subject="上限", value="16", basis="資料", decided_in="ch02")
    entries.append(chapter)
    revised = {
        "glossary": [dict(term="木", definition="枝分かれ", first_chapter="ch06")],
        "conventions": ["です・ます で書く", "新しい題の資料を使う", "コードは動かせる形で載せる"],
    }
    followed = follow_plan(entries, initial_entries(revised))
    assert [(e.id, e.value) for e in followed] == [
        ("L002", "です・ます で書く"),
        ("L003", "新しい題の資料を使う"),
        ("", "16"),
        ("", "木"),
        ("", "コードは動かせる形で載せる"),
    ]
    assert follow_plan(followed, initial_entries(revised)) == followed


def test_values_people_replaced_stay():
    entries = initial_entries(OUTLINE)
    entries[1] = entries[1].model_copy(update=dict(value="である で書く", note="人が差し替えた"))
    assert follow_plan(entries, initial_entries(OUTLINE)) == entries


async def behind(book, run_plan, problem):
    """設計は直っているのに、台帳が古いまま章が止まった本。"""
    s, log, agent = await failed_book(book, run_plan, [problem])
    entries = s.ledger.all_entries()
    old = next(e for e in entries if e.subject == "本全体の決まり 1")
    old.value = "コードは Python 2"
    s.ledger.save(entries)
    log.clear()
    return s, log, agent


async def test_a_stale_ledger_is_fixed_without_planning_again(book, run_plan):
    s, log, agent = await behind(book, run_plan, "【設計】【全体】台帳の決まり 1 が古い")
    assert next_graph(s) == "write" and following(s, "write", "completed") == "write"

    def passing(options, prompt, services):
        data = agent(options, prompt, services)
        if options.output_format["schema"]["title"] == "ContentReview":
            data["errors"] = []
        return data

    await run(book, "write", passing)
    assert [t for t, _ in log] == ["WriterReport", "ContentReview", "CitationReview"]
    assert "コードは Python 2 " not in log[0][1]
    assert "コードは Python 3.13" in [e.value for e in s.ledger.entries()]
    assert s.progress.progress().find("ch01").status == "passed"


async def test_the_same_finding_goes_to_planning_once_the_ledger_is_right(book, run_plan):
    s, _, agent = await failed_book(book, run_plan, ["【設計】【全体】台帳の決まり 1 が古い"])
    assert next_graph(s) == "plan"


async def test_other_design_findings_still_go_to_planning(book, run_plan):
    s, _, _ = await behind(book, run_plan, "【設計】単位の誤り")
    assert next_graph(s) == "plan"


async def test_held_chapters_are_judged_before_finishing(book, run_plan, monkeypatch):
    s, _, agent = await failed_book(book, run_plan, ["【組立】表示"])
    assert next_graph(s) == "finish"
    monkeypatch.setattr(review_returns, "TOOL", "直した道具")
    assert next_graph(s) == "finish"  # ファイルと違う道具を読み込んだままなら、判断しない
    monkeypatch.setattr(review_returns, "tool_digest", lambda: "直した道具")
    assert next_graph(s) == "write"
    await run(book, "write", agent)
    assert next_graph(s) == "finish"


async def test_start_reopens_a_finished_book_once_the_cause_is_fixed(book, run_plan, monkeypatch):
    """仕上げのあとは自動では戻さず、人が Start を押したら、残った章をやり直す。"""
    s, _, _ = await behind(book, run_plan, "【設計】【全体】台帳の決まり 1 が古い")
    s.finish.mark_completed()
    assert next_graph(s) == "revise"
    assert starting_graph(s) == "write"

    shown = Book("book", "本", s.paths.root, simulate=True, created_at="")
    supervisor = Supervisor(cast(Any, None), cast(Any, None), lambda root: s)
    monkeypatch.setattr(supervisor, "ensure_present", lambda book: None)
    monkeypatch.setattr(supervisor, "tick_book", lambda book: None)
    monkeypatch.setattr(supervisor, "live_pid", lambda book: None)
    supervisor.start(shown)
    assert supervisor.load_state(shown)["graph"] == "write"
    assert not s.finish.completed() and next_graph(s) == "write"


async def test_a_finished_book_returns_to_planning_only_after_the_tool_changes(
    book, run_plan, monkeypatch
):
    s, _, _ = await failed_book(book, run_plan, ["【設計】2.1 の合格の条件が付録と逆"])
    s.finish.mark_completed()
    assert starting_graph(s) == "revise"
    monkeypatch.setattr(review_returns, "TOOL", "直した道具")
    assert starting_graph(s) == "plan"
