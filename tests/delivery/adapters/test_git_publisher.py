"""公開用リポジトリに本のサイトを置く（delivery/adapters/git_publisher.py。#74）。

本物の git と、手元に作った bare リポジトリ（GitHub の代わり）で確かめる。
"""

import json
import subprocess
from pathlib import Path

import pytest

from textbook_creator.common.timing import StepTimer
from textbook_creator.delivery.adapters.git_publisher import GitSitePublisher
from textbook_creator.delivery.domain.ports import SitePublisher
from textbook_creator.delivery.domain.publishing import (
    PublishFailedError,
    PublishMetadata,
    PublishSettings,
)


@pytest.fixture(autouse=True)
def git_identity(monkeypatch, tmp_path):
    """手元の git の設定に左右されないよう、名前とメールを決め、全体の設定を読ませない。"""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "テスト")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def remote(tmp_path) -> Path:
    bare = tmp_path / "remote.git"
    git("init", "--bare", "--initial-branch=main", str(bare), cwd=tmp_path)
    return bare


@pytest.fixture
def publisher(tmp_path, remote) -> GitSitePublisher:
    publisher = GitSitePublisher(tmp_path / "books" / ".publish")
    publisher.save_settings(PublishSettings(repo_url=str(remote), site_url=""))
    return publisher


def make_site(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def files_on(remote: Path, branch: str) -> set[str]:
    return set(git("ls-tree", "-r", "--name-only", branch, cwd=remote).split())


def show(remote: Path, branch: str, path: str) -> str:
    return git("show", f"{branch}:{path}", cwd=remote)


def commit_count(remote: Path, branch: str) -> int:
    return int(git("rev-list", "--count", branch, cwd=remote))


def test_settings_are_empty_until_saved_and_then_kept(tmp_path):
    publisher = GitSitePublisher(tmp_path / ".publish")
    assert publisher.settings() == PublishSettings()
    publisher.save_settings(PublishSettings(repo_url="https://example.com/r.git", site_url="x"))
    again = GitSitePublisher(tmp_path / ".publish")
    assert again.settings() == PublishSettings(repo_url="https://example.com/r.git", site_url="x")


def test_first_publish_to_an_empty_repository_makes_the_branch(publisher, remote, tmp_path):
    site = make_site(tmp_path / "site", {"index.html": "目次", "chapters/ch01.html": "第1章"})
    result = publisher.publish(site, "devops", "DevOps", "main")
    assert result.changed is True
    assert result.commit == git("rev-parse", "main", cwd=remote).strip()
    assert files_on(remote, "main") == {
        "devops/index.html",
        "devops/chapters/ch01.html",
        "index.html",
        "catalog.json",
        "robots.txt",
        "_headers",
        "top.css",
    }
    assert show(remote, "main", "devops/chapters/ch01.html") == "第1章"
    # 検索に載せない・ほかのサイトの枠に入れさせない
    assert "Disallow: /" in show(remote, "main", "robots.txt")
    headers = show(remote, "main", "_headers")
    for header in ("X-Robots-Tag: noindex", "X-Frame-Options: DENY", "nosniff"):
        assert header in headers


def test_publish_measures_each_git_step(publisher, remote, tmp_path):
    site = make_site(tmp_path / "site", {"index.html": "目次"})
    timer = StepTimer()
    publisher.publish(site, "devops", "DevOps", "main", timer=timer)
    assert [step.name for step in timer.steps] == [
        "公開用リポジトリを最新に合わせる",
        "本を入れ替える",
        "commit",
        "push",
    ]


def test_pages_may_load_only_files_of_the_site(publisher, remote, tmp_path):
    """CSP：読み込めるのは同じサイトのファイルだけ。埋め込みのスクリプトと装飾は止める（#122）。"""
    site = make_site(tmp_path / "site", {"index.html": "目次"})
    publisher.publish(site, "devops", "DevOps", "main")
    headers = show(remote, "main", "_headers")
    policy = next(
        line.split(":", 1)[1].strip()
        for line in headers.splitlines()
        if line.strip().startswith("Content-Security-Policy:")
    )
    directives = dict(
        (part.split()[0], part.split()[1:]) for part in policy.split(";") if part.strip()
    )
    assert directives["default-src"] == ["'self'"]
    for name in ("script-src", "style-src", "img-src", "font-src"):
        assert directives[name] == ["'self'"]
    assert directives["object-src"] == ["'none'"]
    assert directives["frame-ancestors"] == ["'none'"]
    assert "unsafe-inline" not in policy
    # トップの目次も、埋め込みの装飾を使わずに top.css を読む
    top = show(remote, "main", "index.html")
    assert "<style" not in top and 'href="top.css"' in top
    assert "article" in show(remote, "main", "top.css")


def test_publishing_the_same_site_again_does_not_commit(publisher, remote, tmp_path):
    site = make_site(tmp_path / "site", {"index.html": "目次"})
    first = publisher.publish(site, "devops", "DevOps", "main")
    second = publisher.publish(site, "devops", "DevOps", "main")
    assert second.changed is False
    assert second.commit == first.commit
    assert commit_count(remote, "main") == 1


def test_files_removed_from_the_site_are_removed_from_the_repository(publisher, remote, tmp_path):
    site = make_site(tmp_path / "site", {"index.html": "目次", "old.html": "古い"})
    publisher.publish(site, "devops", "DevOps", "main")
    (site / "old.html").unlink()
    publisher.publish(site, "devops", "DevOps", "main")
    assert "devops/old.html" not in files_on(remote, "main")
    assert "devops/index.html" in files_on(remote, "main")


def test_preview_is_a_separate_branch_and_main_is_left_alone(publisher, remote, tmp_path):
    site = make_site(tmp_path / "site", {"index.html": "第1版"})
    publisher.publish(site, "devops", "DevOps", "main")
    site.joinpath("index.html").write_text("第2版", encoding="utf-8")
    publisher.publish(site, "devops", "DevOps", "preview")
    assert show(remote, "preview", "devops/index.html") == "第2版"
    assert show(remote, "main", "devops/index.html") == "第1版"
    assert commit_count(remote, "main") == 1
    # preview は main から始まる（main にある本も preview で読める）
    assert commit_count(remote, "preview") == 2


def test_the_top_page_lists_every_published_book(publisher, remote, tmp_path):
    publisher.publish(make_site(tmp_path / "a", {"index.html": "A"}), "devops", "DevOps", "main")
    publisher.publish(
        make_site(tmp_path / "b", {"index.html": "B"}), "ai-ml-intro", "AI/ML 入門", "main"
    )
    top = show(remote, "main", "index.html")
    assert 'href="devops/"' in top and "DevOps" in top
    assert 'href="ai-ml-intro/"' in top and "AI/ML 入門" in top
    assert 'name="robots" content="noindex' in top
    # ほかの本のフォルダは残る
    assert {"devops/index.html", "ai-ml-intro/index.html"} <= files_on(remote, "main")


def test_titles_are_escaped_on_the_top_page(publisher, remote, tmp_path):
    site = make_site(tmp_path / "site", {"index.html": "A"})
    publisher.publish(site, "book", "<script>alert(1)</script>", "main")
    top = show(remote, "main", "index.html")
    assert "<script>alert(1)</script>" not in top
    assert "&lt;script&gt;" in top


def test_publish_picks_up_changes_pushed_by_someone_else(publisher, remote, tmp_path):
    """手元の写しが古くても、リモートの最新に合わせてから置く（ほかの本の公開を消さない）。"""
    publisher.publish(make_site(tmp_path / "a", {"index.html": "A"}), "devops", "DevOps", "main")
    other = GitSitePublisher(tmp_path / "other" / ".publish")
    other.save_settings(publisher.settings())
    other.publish(make_site(tmp_path / "b", {"index.html": "B"}), "ai-ml", "AI/ML", "main")
    publisher.publish(make_site(tmp_path / "c", {"index.html": "C"}), "devops", "DevOps", "main")
    assert show(remote, "main", "ai-ml/index.html") == "B"
    assert show(remote, "main", "devops/index.html") == "C"


def test_a_repository_that_cannot_be_reached_fails_with_the_git_output(tmp_path):
    publisher = GitSitePublisher(tmp_path / ".publish")
    publisher.save_settings(PublishSettings(repo_url=str(tmp_path / "ない.git")))
    site = make_site(tmp_path / "site", {"index.html": "A"})
    with pytest.raises(PublishFailedError) as caught:
        publisher.publish(site, "devops", "DevOps", "main")
    message = str(caught.value)
    assert "git clone" in message
    assert "ない.git" in message


def test_publish_without_a_repository_url_fails_before_touching_git(tmp_path):
    publisher = GitSitePublisher(tmp_path / ".publish")
    site = make_site(tmp_path / "site", {"index.html": "A"})
    with pytest.raises(PublishFailedError, match="リポジトリの URL"):
        publisher.publish(site, "devops", "DevOps", "main")
    assert not (tmp_path / ".publish" / "repo").exists()


def test_the_top_page_shows_what_each_book_is_about(publisher, remote, tmp_path):
    """Reading Room のカードに、確定した要件書の紹介を出す（#78）。"""
    metadata = PublishMetadata(
        description="機械学習を <b>ゼロ</b> から",
        audience="Python が書ける人",
        goals=("線形回帰を自分で書ける", "評価の指標を選べる"),
    )
    site = make_site(tmp_path / "site", {"index.html": "A"})
    publisher.publish(site, "ai-ml", "AI/ML 入門", "main", metadata=metadata)
    top = show(remote, "main", "index.html")
    assert "<title>Reading Room</title>" in top
    assert "機械学習を &lt;b&gt;ゼロ&lt;/b&gt; から" in top
    for text in ("対象者", "Python が書ける人", "読んだあとにできること", "評価の指標を選べる"):
        assert text in top
    catalog = json.loads(show(remote, "main", "catalog.json"))
    assert catalog["books"][0]["goals"] == ["線形回帰を自分で書ける", "評価の指標を選べる"]


def test_the_introduction_of_other_books_is_kept(publisher, remote, tmp_path):
    first = PublishMetadata(description="一冊目の紹介")
    publisher.publish(
        make_site(tmp_path / "a", {"index.html": "A"}), "one", "一冊目", "main", metadata=first
    )
    publisher.publish(make_site(tmp_path / "b", {"index.html": "B"}), "two", "二冊目", "main")
    assert "一冊目の紹介" in show(remote, "main", "index.html")


def test_git_site_publisher_satisfies_the_site_publisher_port(tmp_path):
    assert isinstance(GitSitePublisher(tmp_path / ".publish"), SitePublisher)
