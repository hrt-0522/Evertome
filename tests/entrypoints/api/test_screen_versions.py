"""成果物のページで、本のバージョンの記録を見て、控えの先を入れる（#86）。

控えは手元の bare リポジトリ。
"""

import os
import subprocess

from textbook_creator.entrypoints.bootstrap import open_book

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_backup_is_set_and_records_are_listed_on_the_outputs_page(page, server, library, tmp_path):
    remote = tmp_path / "backup.git"
    subprocess.run(
        ["git", "init", "--bare", "--initial-branch=main", str(remote)],
        check=True,
        capture_output=True,
    )
    book = library.create("DevOps", simulate=True)

    page.goto(f"{server.url}/#/books/{book.id}/outputs")
    page.get_by_text("まだ記録はありません").wait_for()
    page.get_by_label("控えのリポジトリの URL").fill(f"file://{remote}")
    page.get_by_role("button", name="保存して送る").click()
    page.get_by_role("button", name="控えの先を変える").wait_for(timeout=30_000)
    page.get_by_text("すべて送りました").wait_for()
    records = page.get_by_role("list", name="バージョンの記録")
    records.get_by_text("これまでの本をバージョンの記録に入れる").wait_for()

    # ループが区切りで記録したものも、次に読み直したときに出る
    (book.root / "book.json").write_text('{"name": "DevOps 2"}\n', encoding="utf-8")
    open_book(book.root).versioning.record("ch01（はじめに）を書く：合格（試行 1 回目）")
    page.reload()
    records.get_by_text("ch01（はじめに）を書く：合格（試行 1 回目）").wait_for()
    if path := os.environ.get("SCREENSHOT_VERSIONS"):
        page.get_by_text("バージョンの記録", exact=True).scroll_into_view_if_needed()
        page.screenshot(path=path, full_page=True)


def test_older_records_are_read_page_by_page(page, server, library):
    """記録は 1 ページ 50 件で区切って読み、それより古い記録は押したときに足す（#148）。"""
    book = library.create("DevOps", simulate=True)
    versioning = open_book(book.root).versioning
    for number in range(52):
        (book.root / "note.md").write_text(f"{number}", encoding="utf-8")
        versioning.record(f"記録 {number:02d}")

    page.goto(f"{server.url}/#/books/{book.id}/outputs")
    records = page.get_by_role("list", name="バージョンの記録")
    records.get_by_text("記録 51").wait_for()
    page.get_by_role("button", name="もっと見る（50 件）").click()
    records.get_by_text("記録 02").wait_for()
    assert records.get_by_text("記録 01").count() == 0
    page.get_by_role("button", name="さらに古い記録を読む").click()
    records.get_by_text("これまでの本をバージョンの記録に入れる（記録 00）").wait_for()
    records.get_by_text("記録 01", exact=True).wait_for()
    assert page.get_by_role("button", name="さらに古い記録を読む").count() == 0
    if path := os.environ.get("SCREENSHOT_VERSIONS_PAGED"):
        page.screenshot(path=path, full_page=True)
