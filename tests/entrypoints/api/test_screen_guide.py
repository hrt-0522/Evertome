"""ユーザーガイド（同梱の使い方）を画面で読む（#487、ADR 0089）。"""

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_guide_opens_from_the_menu_and_follows_links(page, server):
    page.goto(f"{server.url}/books")
    page.get_by_role("navigation").get_by_role("link", name="User guide", exact=True).click()
    page.wait_for_url("**/guide")
    page.get_by_role("heading", name="ユーザーガイド", level=1).wait_for()

    # 目次からページへ（.md のリンクは画面の中のページになる）
    page.get_by_role("main").get_by_role("link", name="チュートリアル", exact=False).first.click()
    page.wait_for_url("**/guide/getting-started/tutorial")
    page.get_by_role("heading", name="手順 1：本を作る").wait_for()
    photo = page.get_by_role("img", name="新しい本の欄", exact=False)
    photo.wait_for()
    photo.scroll_into_view_if_needed()
    page.wait_for_function(
        "(image) => image.complete && image.naturalWidth > 0", arg=photo.element_handle()
    )

    # ほかのページの見出しへのリンクは、その見出しの印に飛ぶ
    page.get_by_role("main").get_by_role("link", name="試すだけのとき").first.click()
    page.wait_for_url("**/guide/getting-started/setup#*")
    heading = page.locator("[id='試すだけのとき']")
    heading.wait_for()
    page.wait_for_function(
        "(element) => Math.abs(element.getBoundingClientRect().top) < 200",
        arg=heading.element_handle(),
    )

    page.get_by_role("link", name="ユーザーガイドの目次へ").click()
    page.wait_for_url("**/guide")


def test_guide_draws_diagrams(page, server):
    page.goto(f"{server.url}/guide/getting-started/what-is-evertome")
    page.locator("main svg[id^='guide-diagram-']").wait_for(timeout=20_000)


def test_unknown_guide_page_says_so(page, server):
    page.goto(f"{server.url}/guide/no-such-page")
    page.get_by_text("使い方のページを読めませんでした").wait_for()
