"""本の一覧の画面から本を消す（ビルドした画面を、本物のサーバーとブラウザで動かす）。

画面の部品を足したら `npm run build` で entrypoints/api/static を作り直すこと（CI が確かめる）。
"""

from textbook_creator.entrypoints.bootstrap import make_supervisor

from .conftest import needs_chromium

pytestmark = needs_chromium


def card(page, book_id: str):
    return page.locator("[data-book-card]", has_text=book_id)


def test_delete_a_book_after_typing_its_folder_name(page, server, library):
    book = library.create("消す本", simulate=True, book_id="delete-me")
    library.create("残す本", simulate=True, book_id="keep-me")
    page.goto(server.url + "/")
    card(page, "delete-me").get_by_role("button", name="消す").click()

    dialog = page.get_by_role("dialog", name="本をごみ箱に移す")
    confirm = dialog.get_by_role("button", name="ごみ箱に移す")
    assert confirm.is_disabled()  # フォルダ名を入れるまでは押せない
    dialog.get_by_role("textbox").fill("keep-me")
    assert confirm.is_disabled()
    dialog.get_by_role("textbox").fill("delete-me")
    confirm.click()

    page.get_by_role("dialog").wait_for(state="detached")
    card(page, "delete-me").wait_for(state="detached")
    assert card(page, "keep-me").count() == 1
    assert not book.root.exists()
    assert len(list((library.books_dir / ".trash").iterdir())) == 1
    assert page.url == server.url + "/books"  # 本のページに移っていない


def test_cancel_keeps_the_book(page, server, library):
    book = library.create("本", simulate=True)
    page.goto(server.url + "/")
    card(page, "本").get_by_role("button", name="消す").click()
    page.get_by_role("dialog").get_by_role("button", name="やめる").click()
    page.get_by_role("dialog").wait_for(state="detached")
    assert book.root.exists()


def test_a_running_book_shows_why_it_cannot_be_deleted(page, server, library):
    book = library.create("動いている本", simulate=True, book_id="running-book")
    make_supervisor(library).save_state(book, desired="running")
    page.goto(server.url + "/")
    card(page, "running-book").get_by_role("button", name="消す").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("textbox").fill("running-book")
    dialog.get_by_role("button", name="ごみ箱に移す").click()
    dialog.get_by_text("Start で動かす指示になっています").wait_for()
    assert book.root.exists()
