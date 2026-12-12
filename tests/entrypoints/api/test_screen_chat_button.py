"""チャット欄の入口は、どのページでも画面の右下に浮かぶボタン 1 つ（#395）。"""

import pytest
from book_fixtures import write_two_chapter_book

from .conftest import needs_chromium

pytestmark = needs_chromium

PHONE = {"width": 375, "height": 812}
DESKTOP = {"width": 1440, "height": 900}


def chat_button(page):
    return page.get_by_role("button", name="Chat", exact=True)


def assert_bottom_right(page, button):
    box = button.bounding_box()
    viewport = page.viewport_size
    assert box is not None
    # 右下の角から 48px 以内に置き、指でも押せる大きさにする
    assert viewport["width"] - (box["x"] + box["width"]) <= 48
    assert viewport["height"] - (box["y"] + box["height"]) <= 48
    assert box["width"] >= 44 and box["height"] >= 44


@pytest.mark.parametrize("viewport", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_chat_button_floats_bottom_right_on_every_page(page, server, library, viewport):
    book = library.create("チャットの本", simulate=True)
    write_two_chapter_book(book.root)
    page.set_viewport_size(viewport)
    for path in ["/books", "/status", f"/books/{book.id}", f"/books/{book.id}/chapters"]:
        page.goto(f"{server.url}{path}")
        button = chat_button(page)
        button.wait_for()
        assert button.count() == 1  # 入口は 1 か所だけ（左の案内・上の帯には置かない）
        assert_bottom_right(page, button)


def test_chat_button_opens_and_closes_the_panel(page, server, library):
    book = library.create("チャットの本", simulate=True)
    page.set_viewport_size(DESKTOP)
    page.goto(f"{server.url}/books/{book.id}")
    nav = page.get_by_role("navigation", name="案内")
    nav.wait_for()
    assert nav.get_by_text("Chat", exact=True).count() == 0

    chat_button(page).click()
    panel = page.get_by_role("complementary", name="Chat")
    panel.wait_for()
    # 開いているあいだは、欄の「閉じる」と重ならないよう浮かぶボタンを隠す
    chat_button(page).wait_for(state="hidden")
    panel.get_by_role("button", name="閉じる").click()
    panel.wait_for(state="detached")
    chat_button(page).wait_for()
