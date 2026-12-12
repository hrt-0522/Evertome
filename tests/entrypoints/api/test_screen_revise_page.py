"""修正のページは、あなたが見るもの（要確認）だけを出し、相談はチャットに渡す（#54、#47 の C1）。"""

from book_fixtures import write_two_chapter_book

from textbook_creator.common.files import write_json_atomic
from textbook_creator.entrypoints.bootstrap import open_book

from .conftest import needs_chromium

pytestmark = needs_chromium


def book_with_items(library):
    """要確認 1 件、採用 1 件、直した 1 件がある、仕上げた本。"""
    book = library.create("修正する本", simulate=True)
    write_two_chapter_book(book.root)
    write_json_atomic(book.paths.finish_state_path, {"status": "completed"})
    store = open_book(book.root).revisions
    stuck = store.add("human", ["ch01"], "図 1-2 の矢印の向きが本文と逆", request="本文に合わせる")
    store.start_fixing(stuck.id)
    store.finish(stuck.id, fixed=False, note="内容の検査で直っていないと言われた", max_attempts=1)
    store.add("human", ["ch02"], "採用したまま待っている項目")
    done = store.add("human", ["ch02"], "直し終えた項目")
    store.start_fixing(done.id)
    store.finish(done.id, fixed=True, note="直した", max_attempts=1)
    assert store.find(stuck.id).status == "needs_human"
    return book, stuck


def test_only_items_for_you_are_shown_with_a_count_of_the_rest(page, server, library):
    book, stuck = book_with_items(library)
    page.goto(f"{server.url}/books/{book.id}/revisions")
    page.locator(f"[data-revision={stuck.id}]").wait_for()
    assert page.locator("[data-revision]").count() == 1  # 採用・直したは出さない
    progress = page.locator("[data-revise-progress]")
    assert "直す待ち 1" in progress.inner_text()
    assert "直した 1" in progress.inner_text()

    page.get_by_role("button", name="すべての修正項目を見る").click()
    page.get_by_role("button", name="すべて 3").click()
    page.locator("[data-revision]", has_text="直し終えた項目").wait_for()
    assert page.locator("[data-revision]").count() == 3


def test_ask_the_chat_about_an_item(page, server, library):
    book, stuck = book_with_items(library)
    page.goto(f"{server.url}/books/{book.id}/revisions")
    card = page.locator(f"[data-revision={stuck.id}]")
    card.get_by_role("button", name="チャットで相談する").click()

    composer = page.locator("aside textarea")
    composer.wait_for()
    text = composer.input_value()
    assert stuck.id in text
    assert "図 1-2 の矢印の向きが本文と逆" in text
    assert "内容の検査で直っていないと言われた" in text  # 最後の経過


def test_retry_a_stuck_item_from_the_chat(page, server, library):
    """チャットの案（作り物）で、要確認の項目をやり直す（#56、#47 の C2）。"""
    book, stuck = book_with_items(library)
    page.goto(f"{server.url}/books/{book.id}/revisions")
    page.locator(f"[data-revision={stuck.id}]").get_by_role(
        "button", name="チャットで相談する"
    ).click()
    page.locator("aside").get_by_role("button", name="送る").click()

    card = page.locator("aside [data-proposal]")
    card.wait_for()
    assert "やり直す案" in card.inner_text() and stuck.id in card.inner_text()
    card.get_by_role("button", name="やり直す").click()
    page.locator(
        "aside", has_text=f"{stuck.id} を、直し方を書き直してやり直しにしました"
    ).wait_for()
    item = open_book(book.root).revisions.find(stuck.id)
    assert (item.status, item.request) == ("accepted", "（作り物）直し方を書き直した")


def test_import_checks_waits_for_the_job_and_shows_what_it_added(page, server, library):
    """機械の検査の取り込みは仕事（202）。終わるまで待ち、足した数を出す（#269）。"""
    book, _ = book_with_items(library)
    page.goto(f"{server.url}/books/{book.id}/revisions")
    page.get_by_role("button", name="機械の検査から取り込む").click()
    page.get_by_text("機械の検査の誤りを、採用の修正項目として 2 件足しました").wait_for(
        timeout=30_000
    )
    assert len(open_book(book.root).revisions.items()) == 5
