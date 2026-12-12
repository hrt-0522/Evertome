"""決めごと台帳のページ：決定を種類ごとに見て、値を差し替える（#58、#47 の B）。"""

from book_fixtures import write_text, write_two_chapter_book

from textbook_creator.domain.ledger import LedgerEntry
from textbook_creator.entrypoints.bootstrap import open_book

from .conftest import needs_chromium

pytestmark = needs_chromium


def book_with_ledger(library):
    book = library.create("台帳の本", simulate=True)
    paths = write_two_chapter_book(book.root)
    write_text(paths.draft_path("ch01"), "<p>外部記憶を使う。</p>")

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
