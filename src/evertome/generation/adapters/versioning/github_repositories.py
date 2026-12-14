"""本の控えを送る非公開の GitHub リポジトリを gh で作る（ports の BackupRepositories。#100）。

本を作ったときに、book-<公開用の名前> の非公開リポジトリを作り、その URL を控えの先にする。
作るのは Mac の gh（GitHub CLI）と、そのログイン（gh auth login）。画面のサーバーは launchd で
動くので、PATH に gh がなくても、Homebrew の置き場所を探す。
聞き返されて止まらないよう、GH_PROMPT_DISABLED=1 で動かす。
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

from evertome.generation.domain.versioning import BackupRepositoryError

# launchd の PATH にないことがある gh の置き場所（Apple シリコンと Intel の Homebrew）
GH_CANDIDATES = (Path("/opt/homebrew/bin/gh"), Path("/usr/local/bin/gh"))
GH_TIMEOUT_SECONDS = 120
GH_MISSING = (
    "gh（GitHub CLI）が見つかりません。Mac のターミナルで brew install gh と gh auth login を"
    "してから、もう一度作ってください"
)


def find_gh() -> Path | None:
    found = shutil.which("gh")
    if found:
        return Path(found)
    return next((path for path in GH_CANDIDATES if path.exists()), None)


class GhBackupRepositories:
    def __init__(self, gh: Path | None = None) -> None:
        self.gh = gh

    def ensure(self, name: str) -> str:
        existing = self.view(name)
        if existing is None:
            output = self.run(["repo", "create", name, "--private"])
            url = next(
                (line.strip() for line in output.splitlines() if line.startswith("https://")), ""
            )
            if not url:
                created = self.view(name)
                if created is None:
                    raise BackupRepositoryError(f"{name} を作ったはずが、見つかりません")
                url = created["url"]
            return clone_url(url)
        if existing.get("visibility") != "PRIVATE":
            raise BackupRepositoryError(
                f"同じ名前のリポジトリ {existing.get('url', name)} が、非公開ではありません。"
                "本を公開のリポジトリに送らないよう、作るのをやめました"
            )
        return clone_url(existing["url"])

    def view(self, name: str) -> dict | None:
        """name のリポジトリがあれば、その URL と公開の範囲。なければ None。"""
        completed = self.call(["repo", "view", name, "--json", "url,visibility"])
        if completed.returncode != 0:
            return None
        return json.loads(completed.stdout)

    def run(self, arguments: list[str]) -> str:
        completed = self.call(arguments)
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout).strip()
            raise BackupRepositoryError(f"gh {' '.join(arguments)} が失敗しました：{detail}")
        return completed.stdout

    def call(self, arguments: list[str]) -> subprocess.CompletedProcess[str]:
        gh = self.gh or find_gh()
        if gh is None or not gh.exists():
            raise BackupRepositoryError(GH_MISSING)
        environment = {**os.environ, "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1"}
        try:
            return subprocess.run(
                [str(gh), *arguments],
                capture_output=True,
                text=True,
                env=environment,
                timeout=GH_TIMEOUT_SECONDS,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise BackupRepositoryError(f"gh を動かせませんでした：{error}") from error


def clone_url(url: str) -> str:
    """https://github.com/<持ち主>/<名前> を、git の送り先の形（.git で終わる）にする。"""
    url = url.strip().rstrip("/")
    return url if url.endswith(".git") else f"{url}.git"
