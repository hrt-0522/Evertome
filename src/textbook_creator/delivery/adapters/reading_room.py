"""テスト公開・公開・戻すの先を、配布用のサイト Reading Room にする（SitePublisher の実装。#416）。

Reading Room は別のリポジトリ（hrt-0522/reading-room。ADR 0066）。Mac では道具のフォルダの隣
（~/Private/Tech/Dev/reading-room）に手元の写しがある。ここでは次の順に動かす：

1. 手元の写しを origin の main の最新に合わせる（殻を GitHub で直していても取り込む）
2. 公開の先の望む状態（environments/staging.json か production.json）の、その本の行だけを
   リリースの名前に書き換える
3. reading-room deploy（reading-room #7）で組み立てて、公開用リポジトリ（textbook_site）の
   ブランチに出す。トップ・見た目・本の一覧を作るのは Reading Room
4. 出せたら、望む状態をコミットして push する（Reading Room の main ＝ 今出ているもの）。
   出せなかったら、望む状態のファイルを元に戻す

TC が持つのは、公開の設定（公開用リポジトリの URL・サイトの URL）と、リリースの置き場
（books/.publish/releases/）だけ。Reading Room は置き場をフォルダのまま読む。
push は手元の git の認証。パスワードを聞かれて止まらないよう GIT_TERMINAL_PROMPT=0 で動かす。
"""

import json
import os
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

from textbook_creator.common.file_lock import FileStateLock
from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.common.timing import StepTimer
from textbook_creator.contracts.delivery import ReleaseManifest
from textbook_creator.delivery.domain.publishing import (
    BRANCHES,
    PublishCommit,
    PublishFailedError,
    PublishSettings,
    PublishTarget,
)

# 公開の先と、Reading Room の望む状態のファイルの名前
ENVIRONMENTS: dict[PublishTarget, str] = {
    PublishTarget.PREVIEW: "staging",
    PublishTarget.PRODUCTION: "production",
}
# 組み立てと push は、サイトの大きさ（数十 MB）とネットワークしだいで数分かかる
COMMAND_TIMEOUT_SECONDS = 900

Runner = Callable[[list[str], Path], subprocess.CompletedProcess[str]]


def run_command(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise PublishFailedError(
            f"{' '.join(command[:3])} が {COMMAND_TIMEOUT_SECONDS} 秒で終わりませんでした"
        ) from error
    except FileNotFoundError as error:
        raise PublishFailedError(f"{command[0]} が見つかりません（PATH にありません）") from error


class ReadingRoomPublisher:
    def __init__(
        self, root: Path, reading_room: Path, releases: Path, *, run: Runner | None = None
    ) -> None:
        self.root = root
        self.settings_path = root / "settings.json"
        self.reading_room = reading_room
        self.releases = releases
        self.runner = run
        self.lock = FileStateLock.for_path(root / ".lock")

    # ---- 設定 ----------------------------------------------------------------

    def settings(self) -> PublishSettings:
        data = read_json(self.settings_path) or {}
        return PublishSettings(repo_url=data.get("repo_url", ""), site_url=data.get("site_url", ""))

    def save_settings(self, settings: PublishSettings) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        write_json_atomic(self.settings_path, settings.to_json())

    # ---- 出す ----------------------------------------------------------------

    def publish(
        self,
        package: Path,
        manifest: ReleaseManifest,
        target: PublishTarget,
        *,
        timer: StepTimer | None = None,
    ) -> PublishCommit:
        repo_url = self.settings().repo_url
        if not repo_url:
            raise PublishFailedError("公開用リポジトリの URL が設定されていません")
        if not (self.reading_room / ".git").exists():
            raise PublishFailedError(
                f"Reading Room の手元の写しがありません：{self.reading_room}"
                "（hrt-0522/reading-room を道具のフォルダの隣に clone してください）"
            )
        timer = timer or StepTimer()
        environment = ENVIRONMENTS[target]
        relative = f"environments/{environment}.json"
        desired_state = self.reading_room / relative
        slug = manifest.book.slug
        self.root.mkdir(parents=True, exist_ok=True)
        with self.lock.hold():
            with timer.step("Reading Room を最新に合わせる"):
                self.git("fetch", "--quiet", "origin", "main")
                self.git("checkout", "--quiet", "--force", "-B", "main", "origin/main")
                self.git("reset", "--quiet", "--hard", "origin/main")
            content = read_json(desired_state) or {"schema_version": "1", "books": {}}
            content["books"] = {
                **content.get("books", {}),
                slug: {"release_id": manifest.release_id},
            }
            content["books"] = dict(sorted(content["books"].items()))
            desired_state.write_text(
                json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            try:
                with timer.step("組み立てて出す"):
                    answer = self.deploy(desired_state, repo_url, BRANCHES[target])
            except PublishFailedError:
                self.git("checkout", "--quiet", "--", relative)
                raise
            with timer.step("望む状態を記録する"):
                if self.git("status", "--porcelain", "--", relative).strip():
                    self.git("add", "--", relative)
                    self.git(
                        "commit",
                        "--quiet",
                        "--message",
                        f"{environment}: {slug} を {manifest.release_id[:12]} にする",
                    )
                    self.git("push", "--quiet", "origin", "HEAD:refs/heads/main")
        return PublishCommit(changed=bool(answer.get("changed")), commit=answer.get("commit"))

    def run(self, command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        """コマンドを動かす（渡されなければ、そのときの run_command。テストが差し替えられる）。"""
        return (self.runner or run_command)(command, cwd)

    def deploy(self, desired_state: Path, repo_url: str, branch: str) -> dict[str, Any]:
        """reading-room deploy を動かし、最後の行の JSON（結果）を返す。"""
        command = [
            "uv",
            "run",
            "--project",
            str(self.reading_room),
            "--frozen",
            "reading-room",
            "deploy",
            "--environment",
            str(desired_state),
            "--releases",
            str(self.releases),
            "--site-repo",
            repo_url,
            "--branch",
            branch,
            "--work",
            str(self.reading_room / ".cache"),
            "--json",
        ]
        completed = self.run(command, self.reading_room)
        if completed.returncode != 0:
            output = (completed.stderr or completed.stdout).strip()
            raise PublishFailedError(
                f"reading-room deploy が失敗しました（終了コード {completed.returncode}）：{output}"
            )
        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        try:
            answer = json.loads(lines[-1])
        except (IndexError, json.JSONDecodeError) as error:
            raise PublishFailedError(
                f"reading-room deploy の答えが読めません：{completed.stdout[-500:]}"
            ) from error
        if not isinstance(answer, dict):
            raise PublishFailedError("reading-room deploy の答えの形が違います")
        return answer

    def git(self, *args: str) -> str:
        completed = self.run(["git", *args], self.reading_room)
        if completed.returncode != 0:
            output = (completed.stderr or completed.stdout).strip()
            raise PublishFailedError(
                f"Reading Room の git {args[0]} が失敗しました"
                f"（終了コード {completed.returncode}）：{output}"
            )
        return completed.stdout
