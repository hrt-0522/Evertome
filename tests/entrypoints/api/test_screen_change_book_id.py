"""本の設定で、題から作ったフォルダ名を英語の名前に移す（#207・#360）。本のトップは案内だけ出す。"""

import json
from urllib.parse import unquote

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_move_a_legacy_folder_to_its_english_name(page, server, library):
    root = library.books_dir / "LLM_入門"
    root.mkdir(parents=True)
    (root / "book.json").write_text(
        json.dumps({"name": "LLM 入門", "simulate": True, "created_at": "2026-11-23"}),
        encoding="utf-8",
    )
    page.goto(f"{server.url}/books/LLM_入門")
    page.locator("[data-book-id-notice]").get_by_role("link", name="Settings").click()
    page.wait_for_url("**/settings")
    page.get_by_label("移す先の英語の名前").fill("llm-intro")
    page.get_by_role("button", name="英語の名前に移す").click()
    page.wait_for_url("**/books/llm-intro/settings")
    assert (library.books_dir / "llm-intro" / "book.json").exists()
    assert not root.exists()
    assert page.get_by_text("英語の名前になっていません").count() == 0


def test_an_english_folder_shows_no_move(page, server, library):
    book = library.create("DevOps 入門", simulate=True, book_id="devops")
    page.goto(f"{server.url}/books/{book.id}")
    page.get_by_role("heading", name="DevOps 入門").wait_for()
    assert page.get_by_text("英語の名前になっていません").count() == 0
    assert unquote(page.url).endswith("/books/devops")
