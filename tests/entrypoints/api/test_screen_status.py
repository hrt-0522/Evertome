"""状態の画面（#379）：全部の本を 1 行ずつ見張り、待ちの種類で絞り、あなたの番から本へ移る。"""

import re

from .conftest import needs_chromium
from .test_screen_narrow_and_axe import axe_violations

pytestmark = needs_chromium


def test_watch_every_book_and_filter_by_what_it_waits_for(page, server, library):
    library.create("一冊め", simulate=True, book_id="first-book")
    library.create("二冊め", simulate=True, book_id="second-book")
    page.goto(f"{server.url}/books")
    nav = page.get_by_role("navigation", name="案内")
    nav.get_by_role("link", name="Generation").click()  # Status は生成の基盤の中（ADR 0100）
    page.wait_for_url("**/generation")
    status_link = nav.get_by_role("link", name=re.compile(r"^Status\s*（あなたの番 2 つ）$"))
    status_link.click()
    page.wait_for_url("**/status")
    page.get_by_role("heading", name="Status").wait_for()

    table = page.get_by_role("table", name="本の状態")
    table.get_by_role("link", name="一冊め").wait_for()
    assert table.get_by_role("row").count() == 3  # 見出し＋2 冊
    assert table.get_by_role("link", name="要件定義を進めて要件書を作る").count() == 2
    page.get_by_text("あなたの番は全部で 2 つ").wait_for()
    assert axe_violations(page) == []

    page.get_by_label("待ち").select_option("quota")
    page.wait_for_url("**/status?wait=quota")
    page.get_by_text("この待ちの本はありません").wait_for()
    page.get_by_text("あなたの番は全部で 2 つ").wait_for()  # 絞っても数は全部の本
    page.get_by_label("待ち").select_option("person")
    table.get_by_role("link", name="二冊め").wait_for()

    table.get_by_role("row", name="二冊め").get_by_role(
        "link", name="要件定義を進めて要件書を作る"
    ).click()
    page.wait_for_url("**/books/second-book/requirements")


def test_backup_and_publish_show_on_each_row(page, server, library):
    """控えと公開の状態を本ごとに並べ、公開の画面へ移る（#101）。"""
    library.create("一冊め", simulate=True, book_id="first-book")
    page.goto(f"{server.url}/status")
    row = page.get_by_role("table", name="本の状態").get_by_role("row", name=re.compile("一冊め"))
    row.get_by_role("link", name="未設定").wait_for()
    row.get_by_text("公開用の名前なし").wait_for()
    # 控えは本の設定、公開は Releases で直す（#547）
    row.get_by_role("link", name="未設定").click()
    page.wait_for_url("**/books/first-book/settings")
    page.get_by_role("region", name="控え").wait_for()
