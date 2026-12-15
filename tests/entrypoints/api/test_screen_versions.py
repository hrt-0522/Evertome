"""本の設定で控えの先を入れ、Changelog で本のバージョンの記録を見る（#86・#547）。

控えは手元の bare リポジトリ。
"""

import os
import subprocess

from evertome.entrypoints.bootstrap import open_book

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_backup_is_set_on_the_book_settings_page_and_records_go_to_the_changelog(
    page, server, library, tmp_path
):
    """控えは本の設定で入れ、記録の一覧は Changelog だけに出す（#547）。"""
    remote = tmp_path / "backup.git"
    subprocess.run(
        ["git", "init", "--bare", "--initial-branch=main", str(remote)],
        check=True,
        capture_output=True,
    )
    book = library.create("DevOps", simulate=True)

    page.goto(f"{server.url}/books/{book.id}/settings")
    backup = page.get_by_role("region", name="控え")
    backup.get_by_label("控えのリポジトリの URL").fill(f"file://{remote}")
    backup.get_by_role("button", name="保存して送る").click()
    backup.get_by_role("button", name="控えの先を変える").wait_for(timeout=30_000)
    backup.get_by_text("すべて送りました").wait_for()

    # ループが区切りで記録したものは、Changelog の記録の一覧に出る
    (book.root / "book.json").write_text('{"name": "DevOps 2"}\n', encoding="utf-8")
    open_book(book.root).versioning.record("ch01（はじめに）を書く：合格（試行 1 回目）")
    page.goto(f"{server.url}/books/{book.id}/changes")
    records = page.get_by_role("navigation", name="記録の一覧")
    records.get_by_text("ch01（はじめに）を書く：合格（試行 1 回目）").wait_for()
    records.get_by_text("これまでの本をバージョンの記録に入れる").wait_for()
    if path := os.environ.get("SCREENSHOT_VERSIONS"):
        page.screenshot(path=path, full_page=True)

    # Releases には公開のことだけを置き、記録の一覧と控えは出さない
    page.goto(f"{server.url}/books/{book.id}/releases")
    page.get_by_role("region", name="テスト公開").wait_for()
    assert page.get_by_role("list", name="バージョンの記録").count() == 0
    assert page.get_by_label("控えのリポジトリの URL").count() == 0


def test_older_records_are_read_page_by_page(page, server, library):
    """記録は 1 ページ 50 件で区切って読み、それより古い記録は押したときに足す（#148）。"""
    book = library.create("DevOps", simulate=True)
    versioning = open_book(book.root).versioning
    for number in range(52):
        (book.root / "note.md").write_text(f"{number}", encoding="utf-8")
        versioning.record(f"記録 {number:02d}")

    page.goto(f"{server.url}/books/{book.id}/changes")
    records = page.get_by_role("navigation", name="記録の一覧")
    records.get_by_text("記録 51").wait_for()
    records.get_by_text("記録 02").wait_for()
    assert records.get_by_text("記録 01", exact=True).count() == 0
    page.get_by_role("button", name="さらに古い記録").click()
    records.get_by_text("これまでの本をバージョンの記録に入れる（記録 00）").wait_for()
    records.get_by_text("記録 01", exact=True).wait_for()
    assert page.get_by_role("button", name="さらに古い記録").count() == 0
    if path := os.environ.get("SCREENSHOT_VERSIONS_PAGED"):
        page.screenshot(path=path, full_page=True)
