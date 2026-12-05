"""本の一覧で、アプリのログインの長期トークンを入れる。"""

from textbook_creator.adapters.claude.login import AppLogin

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_paste_a_token_on_the_books_page(page, server):
    page.goto(server.url)
    panel = page.get_by_role("region", name="アプリのログイン")
    panel.get_by_text("まだ入れていません").wait_for()
    panel.get_by_label("長期トークン").fill("sk-ant-api03-wrong")
    panel.get_by_role("button", name="保存").click()
    panel.get_by_text("これは API キー").wait_for()

    panel.get_by_label("長期トークン").fill("sk-ant-oat01-from-screen")
    panel.get_by_role("button", name="保存").click()
    panel.get_by_text("入れてあります").wait_for()
    assert AppLogin().token() == "sk-ant-oat01-from-screen"
    assert panel.get_by_role("button", name="入れ直す").is_visible()
