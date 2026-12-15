"""公開の設定は全体の設定で入れ、本の「公開」のページから公開する（#74・#360）。

公開用リポジトリは、手元に作った bare リポジトリにする。
"""

import subprocess

import pytest

from evertome.common.files import read_json

from .conftest import needs_chromium

pytestmark = [needs_chromium, pytest.mark.usefixtures("git_identity", "reading_room")]


@pytest.fixture
def git_identity(monkeypatch, tmp_path):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "テスト")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")


def test_set_up_then_preview_and_publish_from_the_releases_page(page, server, library, tmp_path):
    remote = tmp_path / "remote.git"
    subprocess.run(
        ["git", "init", "--bare", "--initial-branch=main", str(remote)],
        check=True,
        capture_output=True,
    )
    from book_fixtures import write_two_chapter_book

    book = library.create("DevOps", simulate=True)
    # 公開は本のバージョンから作り直すので、設計書と原稿が要る（#318）
    write_two_chapter_book(book.root)
    book.paths.site_dir.mkdir(parents=True, exist_ok=True)
    (book.paths.site_dir / "index.html").write_text("目次", encoding="utf-8")

    # 公開の設定（全部の本で共通）は、全体の設定のページで入れる
    page.goto(f"{server.url}/books/{book.id}/releases")
    page.get_by_role("link", name="公開の設定を変える").click()
    page.wait_for_url("**/settings")
    page.get_by_label("公開用リポジトリの URL").fill(str(remote))
    page.get_by_label("サイトの URL", exact=True).fill("https://x.pages.dev")
    page.get_by_role("button", name="設定を保存").click()
    page.get_by_role("button", name="公開の設定を変える").wait_for()

    page.goto(f"{server.url}/books/{book.id}/releases")
    page.get_by_text("https://x.pages.dev").first.wait_for()

    page.get_by_label("公開用の名前").fill("devops")
    page.get_by_role("button", name="名前を保存").click()
    page.get_by_text("先に公開用の名前を決めてください").wait_for(state="detached")
    assert read_json(book.paths.meta_path)["publish_slug"] == "devops"

    # テスト公開と本番の公開は、カードを分ける（#547）
    preview = page.get_by_role("region", name="テスト公開")
    production = page.get_by_role("region", name="公開", exact=True)
    preview.get_by_text("まだ出していません").wait_for()
    production.get_by_text("まだ出していません").wait_for()
    # 公開は、テスト公開に出したものを上げるので、テスト公開の前は押せない（#319）
    assert production.get_by_role("button", name="公開", exact=True).is_disabled()
    preview.get_by_role("button", name="テスト公開", exact=True).click()
    page.get_by_role("link", name="https://preview.x.pages.dev/devops/").wait_for(timeout=30_000)
    production.get_by_text("テスト公開に出ているもの（本のバージョン").wait_for()
    preview.get_by_text("作って出した").wait_for()
    # 公開の前に、上げるものの関門の結果と機械の採点を見せる（止めない。#321）
    conditions = production.get_by_role("region", name="公開の条件")
    conditions.get_by_text("機械の採点").wait_for()
    conditions.get_by_text("出典の密度").wait_for()
    assert production.get_by_role("button", name="公開", exact=True).is_enabled()
    production.get_by_role("button", name="公開", exact=True).click()
    page.get_by_role("link", name="https://x.pages.dev/devops/").wait_for(timeout=30_000)
    production.get_by_text("テスト公開から上げた").wait_for()
    branches = subprocess.run(
        ["git", "branch", "--list"], cwd=remote, check=True, capture_output=True, text=True
    ).stdout
    assert "main" in branches and "preview" in branches
