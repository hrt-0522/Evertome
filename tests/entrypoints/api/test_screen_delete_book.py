"""本の一覧の画面から本を消す（ビルドした画面を、本物のサーバーとブラウザで動かす）。

画面の部品を足したら `npm run build` で entrypoints/api/static を作り直すこと（CI が確かめる）。
"""

import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn

from textbook_creator.adapters.storage.library import Library
from textbook_creator.entrypoints.api.app import create_app
from textbook_creator.entrypoints.api.security import RequestGuard
from textbook_creator.entrypoints.bootstrap import make_supervisor, open_book


def chromium_ready() -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    with sync_playwright() as playwright:
        return Path(playwright.chromium.executable_path).exists()


pytestmark = pytest.mark.skipif(not chromium_ready(), reason="Chromium がまだ入っていない")


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture
def library(tmp_path) -> Library:
    return Library(tmp_path / "books")


@pytest.fixture
def server(library) -> Iterator[str]:
    """画面のサーバーを、空いているポートで裏に起こす。見回りはしない。"""
    port = free_port()
    app = create_app(
        library,
        make_supervisor(library),
        RequestGuard(port),
        supervise=False,
        open_book=open_book,
    )
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    running = uvicorn.Server(config)
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not running.started:
        assert time.monotonic() < deadline, "サーバーが起きませんでした"
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    running.should_exit = True
    thread.join(10)


@pytest.fixture
def page(server):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        opened = browser.new_page()
        errors: list[str] = []
        opened.on("pageerror", lambda error: errors.append(str(error)))
        yield opened
        browser.close()
        assert not errors, errors


def card(page, book_id: str):
    return page.locator("[data-book-card]", has_text=book_id)


def test_delete_a_book_after_typing_its_folder_name(page, server, library):
    book = library.create("消す本", simulate=True)
    library.create("残す本", simulate=True)
    page.goto(server + "/")
    card(page, "消す本").get_by_role("button", name="消す").click()

    dialog = page.get_by_role("dialog", name="本をごみ箱に移す")
    confirm = dialog.get_by_role("button", name="ごみ箱に移す")
    assert confirm.is_disabled()  # フォルダ名を入れるまでは押せない
    dialog.get_by_role("textbox").fill("残す本")
    assert confirm.is_disabled()
    dialog.get_by_role("textbox").fill("消す本")
    confirm.click()

    page.get_by_role("dialog").wait_for(state="detached")
    card(page, "消す本").wait_for(state="detached")
    assert card(page, "残す本").count() == 1
    assert not book.root.exists()
    assert len(list((library.books_dir / ".trash").iterdir())) == 1
    assert page.url == server + "/"  # 本のページに移っていない


def test_cancel_keeps_the_book(page, server, library):
    book = library.create("本", simulate=True)
    page.goto(server + "/")
    card(page, "本").get_by_role("button", name="消す").click()
    page.get_by_role("dialog").get_by_role("button", name="やめる").click()
    page.get_by_role("dialog").wait_for(state="detached")
    assert book.root.exists()


def test_a_running_book_shows_why_it_cannot_be_deleted(page, server, library):
    book = library.create("動いている本", simulate=True)
    make_supervisor(library).save_state(book, desired="running")
    page.goto(server + "/")
    card(page, "動いている本").get_by_role("button", name="消す").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("textbox").fill("動いている本")
    dialog.get_by_role("button", name="ごみ箱に移す").click()
    dialog.get_by_text("Start で動かす指示になっています").wait_for()
    assert book.root.exists()
