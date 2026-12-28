"""決めごと台帳のページ：決定を種類ごとに見て、値を差し替える（#58、#47 の B）。"""

from book_fixtures import write_text, write_two_chapter_book

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.domain.ledger import LedgerCandidate, LedgerEntry

from .conftest import needs_chromium

pytestmark = needs_chromium


def book_with_ledger(library):
    book = library.create("台帳の本", simulate=True)
    paths = write_two_chapter_book(book.root)
    write_text(paths.draft_path("ch01"), "<p>外部記憶を使う。1 つ目と一つ目。</p>")

    def entry(entry_id, kind, subject, value, status="decided"):
        return LedgerEntry(
            id=entry_id,
            kind=kind,
            subject=subject,
            value=value,
            basis="計画で決めた",
            decided_in="計画",
            status=status,
        )

    open_book(book.root).ledger.save(
        [
            entry("L001", "用語", "用語「記憶」", "外部記憶"),
            entry("L002", "バージョン", "Python のバージョン", "3.13"),
            entry("L003", "用語", "用語「道具」", "道具", status="rejected"),
        ]
    )
    return book


def test_decisions_are_listed_by_kind_and_a_value_can_be_replaced(page, server, library):
    book = book_with_ledger(library)
    page.goto(f"{server.url}/books/{book.id}")
    page.get_by_role("link", name="Decisions").click()
    page.locator("[data-ledger-entry=L001]").wait_for()

    assert page.locator("[data-ledger-kind=用語] [data-ledger-entry]").count() == 1
    assert page.locator("[data-ledger-kind=バージョン] [data-ledger-entry]").count() == 1
    assert page.locator("[data-ledger-entry=L003]").count() == 0  # 却下は「却下も見る」で出す
    page.get_by_placeholder("決めごと・値で探す").fill("Python")
    assert page.locator("[data-ledger-entry]").count() == 1
    page.get_by_placeholder("決めごと・値で探す").fill("")

    card = page.locator("[data-ledger-entry=L001]")
    card.get_by_role("button", name="値を差し替える").click()
    card.get_by_placeholder("新しい値").fill("長期メモリ")
    card.get_by_role("button", name="差し替えて本文をそろえる").click()
    page.get_by_text("本文をそろえる修正項目を").wait_for()

    services = open_book(book.root)
    assert services.ledger.find("L001")[1].value == "長期メモリ"
    assert any("外部記憶" in item.problem for item in services.revisions.items())


def test_triage_waits_for_the_job_and_shows_the_report(page, server, library):
    """振り分け直すのは仕事（202）。終わるまで待ち、報告（仕事の summary）を出す（#269）。"""
    book = book_with_ledger(library)
    ledger = open_book(book.root).ledger
    ledger.merge(
        "仕上げ",
        [LedgerCandidate(kind="用語", subject="序数", value="1 つ目", avoid=["一つ目"], basis="")],
        status="candidate",
    )
    page.goto(f"{server.url}/books/{book.id}")
    page.get_by_role("link", name="Decisions").click()
    page.get_by_role("button", name="振り分け直す").click()
    page.get_by_text("台帳の候補：自動で承認 1 件").wait_for(timeout=30_000)
    assert all(entry.status != "candidate" for entry in open_book(book.root).ledger.all_entries())
