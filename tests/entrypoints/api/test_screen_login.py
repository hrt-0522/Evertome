"""全体の設定で、アプリのログインの長期トークンを入れる（#360）。本の一覧は、入れていなければ案内だけ出す。"""

from evertome.generation.adapters.claude.login import AppLogin

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_books_page_points_to_the_settings_when_no_token(page, server):
    page.goto(server.url)
    notice = page.locator("[data-login-notice]")
    notice.get_by_text("まだ入れていません").wait_for()
    notice.get_by_role("link", name="Settings").click()
    page.wait_for_url("**/settings")
    page.get_by_role("region", name="アプリのログイン").wait_for()


def test_paste_a_token_on_the_settings_page(page, server):
    page.goto(server.url + "/settings")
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
    page.goto(server.url + "/books")
    page.get_by_role("heading", name="Books").wait_for()
    page.wait_for_load_state("networkidle")
    assert page.locator("[data-login-notice]").count() == 0  # 使えるあいだは何も出さない
