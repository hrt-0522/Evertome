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
