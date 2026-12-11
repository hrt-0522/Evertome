"""本のサイトを、公開用の GitHub リポジトリに git で置く（domain/ports.py の SitePublisher。#74）。

置き場所（books/.publish/。名前が「.」で始まり book.json もないので、本としては出ない）：
- settings.json：公開用リポジトリの URL と、Cloudflare Pages のサイトの URL（3 冊で共通）
- repo/：公開用リポジトリの手元の写し。毎回リモートの最新に合わせてから置くので、手で触らない
- .lock：2 冊を同時に公開しても、写しを取り合わないためのロック

push は手元の git の認証（いつもの push と同じ）を使う。パスワードを聞かれて止まらないよう、
GIT_TERMINAL_PROMPT=0 で動かす。
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

from textbook_creator.adapters.publish.top_page import (
    HEADERS_FILE,
    ROBOTS_TXT,
    TOP_CSS,
    PublishedBook,
    top_page,
)
from textbook_creator.adapters.storage.lock import FileStateLock
from textbook_creator.common.files import now_iso, read_json, write_json_atomic
from textbook_creator.common.timing import StepTimer
from textbook_creator.domain.publishing import (
    PublishCommit,
    PublishFailedError,
    PublishMetadata,
    PublishSettings,
)

CATALOG_FILE = "catalog.json"
# clone と push は、サイトの大きさ（数十 MB）とネットワークしだいで数分かかる
GIT_TIMEOUT_SECONDS = 900


class GitSitePublisher:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.settings_path = root / "settings.json"
        self.repo_dir = root / "repo"
        self.lock = FileStateLock.for_path(root / ".lock")

    # ---- 設定 ----------------------------------------------------------------

    def settings(self) -> PublishSettings:
        data = read_json(self.settings_path) or {}
        return PublishSettings(repo_url=data.get("repo_url", ""), site_url=data.get("site_url", ""))

    def save_settings(self, settings: PublishSettings) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        write_json_atomic(self.settings_path, settings.to_json())

    # ---- 公開 ----------------------------------------------------------------

    def publish(
        self,
        site: Path,
        slug: str,
        title: str,
        branch: str,
        *,
        metadata: PublishMetadata | None = None,
        timer: StepTimer | None = None,
    ) -> PublishCommit:
        repo_url = self.settings().repo_url
        if not repo_url:
            raise PublishFailedError("公開用リポジトリの URL が設定されていません")
        timer = timer or StepTimer()
        with self.lock.hold():
            with timer.step("公開用リポジトリを最新に合わせる"):
                self.prepare(repo_url, branch)
            with timer.step("本を入れ替える"):
                book_changed = self.replace_book(site, slug)
                self.write_top_files(slug, title, book_changed, metadata or PublishMetadata())
                self.git("add", "--all")
                unchanged = not self.git("status", "--porcelain").strip()
            if unchanged:
                return PublishCommit(changed=False, commit=self.head())
            with timer.step("commit"):
                self.git("commit", "--message", f"{title}（{slug}）を公開する")
            with timer.step("push"):
                self.git("push", "origin", f"HEAD:refs/heads/{branch}")
            return PublishCommit(changed=True, commit=self.head())

    def prepare(self, repo_url: str, branch: str) -> None:
        """手元の写しを、branch のリモートの最新に合わせる。

        リモートに branch がなければ main から、main もなければ空から始める。
        前に push に失敗して残った commit や、手で触ったファイルは捨てる。
        """
        if not (self.repo_dir / ".git").exists():
            if self.repo_dir.exists():
                shutil.rmtree(self.repo_dir)
            self.root.mkdir(parents=True, exist_ok=True)
            self.run(["git", "clone", repo_url, str(self.repo_dir)], cwd=self.root)
        else:
            self.git("remote", "set-url", "origin", repo_url)
        self.git("fetch", "--prune", "origin")
        for start in (branch, "main"):
            if self.remote_has(start):
                self.git("checkout", "--force", "-B", branch, f"origin/{start}")
                self.git("reset", "--hard", f"origin/{start}")
                break
        else:
            self.git("checkout", "--force", "--orphan", branch)
            self.git("rm", "-r", "--quiet", "--cached", "--ignore-unmatch", ".")
        self.git("clean", "-d", "--force", "-x")

    def replace_book(self, site: Path, slug: str) -> bool:
        """<slug>/ を site の中身で置き換え、前と変わったかを返す（消えたファイルも消える）。"""
        target = self.repo_dir / slug
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(site, target)
        self.git("add", "--all", "--", slug)
        return bool(self.git("status", "--porcelain", "--", slug).strip())

    def write_top_files(
        self, slug: str, title: str, book_changed: bool, metadata: PublishMetadata
    ) -> None:
        """本の一覧（catalog.json）を直し、トップのファイルを書き出す。

        トップのファイル：目次（index.html・top.css）・robots.txt・_headers。

        公開した日時は、本の中身が変わったときだけ書き換える（同じ中身なら commit しないため）。
        """
        catalog_path = self.repo_dir / CATALOG_FILE
        entries = {
            entry["slug"]: PublishedBook(
                entry["slug"],
                entry["title"],
                entry["published_at"],
                PublishMetadata.from_fields(entry),
            )
            for entry in (read_json(catalog_path) or {}).get("books", [])
        }
        previous = entries.get(slug)
        published_at = (
            previous.published_at if previous is not None and not book_changed else now_iso()
        )
        entries[slug] = PublishedBook(slug, title, published_at, metadata)
        books = sorted(entries.values(), key=lambda book: book.slug)
        catalog_path.write_text(
            json.dumps({"books": [book.to_json() for book in books]}, ensure_ascii=False, indent=2)
            + "\n",
            encoding="utf-8",
        )
        (self.repo_dir / "index.html").write_text(top_page(books), encoding="utf-8")
        (self.repo_dir / "top.css").write_text(TOP_CSS, encoding="utf-8")
        (self.repo_dir / "robots.txt").write_text(ROBOTS_TXT, encoding="utf-8")
        (self.repo_dir / "_headers").write_text(HEADERS_FILE, encoding="utf-8")

    # ---- git ----------------------------------------------------------------

    def remote_has(self, branch: str) -> bool:
        completed = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branch}"],
            cwd=self.repo_dir,
            capture_output=True,
            text=True,
            env=self.environment(),
        )
        return completed.returncode == 0

    def head(self) -> str | None:
        completed = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", "HEAD"],
            cwd=self.repo_dir,
            capture_output=True,
            text=True,
            env=self.environment(),
        )
        return completed.stdout.strip() or None

    def git(self, *args: str) -> str:
        return self.run(["git", *args], cwd=self.repo_dir)

    def run(self, command: list[str], cwd: Path) -> str:
        """git を動かす。

        失敗したら、動かしたコマンドと git の出力をそのまま PublishFailedError にする。
        """
        shown = " ".join(command[:2])
        try:
            completed = subprocess.run(
                command,
                cwd=cwd,
                capture_output=True,
                text=True,
                env=self.environment(),
                timeout=GIT_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as error:
            raise PublishFailedError(
                f"{shown} が {GIT_TIMEOUT_SECONDS} 秒で終わりませんでした"
            ) from error
        except FileNotFoundError as error:
            raise PublishFailedError("git が見つかりません（PATH に git がありません）") from error
        if completed.returncode != 0:
            output = (completed.stderr or completed.stdout).strip()
            raise PublishFailedError(
                f"{shown} が失敗しました（終了コード {completed.returncode}）：{output}"
            )
        return completed.stdout

    @staticmethod
    def environment() -> dict[str, str]:
        return {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
