"""本のバージョンを、本のフォルダの git で記録する（domain/ports.py の BookVersioning。#86）。

- 記録：books/<本>/.git。記録に入れないものは .gitignore に書く（domain/versioning.py）
- 控え：git の origin（本人が画面で入れた、本ごとの非公開の GitHub リポジトリ）の main に送る。
  送るのは手元の git の認証（いつもの push と同じ）。パスワードを聞かれて止まらないよう、
  GIT_TERMINAL_PROMPT=0 で動かす
- 控えを送った時刻と、最後の失敗は .git/textbook-creator-backup.json に残す（記録には入れない）
- 記録ごとの変わったファイルの数は .git/textbook-creator-file-counts.json に残す。記録は
  変わらないので、一度数えれば数え直さない（画面は 15 秒ごとに一覧を読む。#204）
- 画面のサーバーとループが同時に記録しても取り合わないよう、本のフォルダの .versioning.lock で
  待たせる

本のフォルダは道具のリポジトリの中（無視されている場所）にあるので、git には GIT_DIR と
GIT_WORK_TREE を必ず渡す。渡さないと、本の .git がないときに道具のリポジトリを触ってしまう。
"""

import os
import subprocess
import tarfile
import tempfile
from pathlib import Path

from textbook_creator.common.file_lock import FileStateLock
from textbook_creator.common.files import now_iso, read_json, write_json_atomic
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.versioning import (
    BACKUP_BRANCH,
    INITIAL_MESSAGE,
    BackupStatus,
    UnknownVersionError,
    VersionEntry,
    VersioningError,
    check_commit,
    check_remote_url,
    gitignore_text,
)

# 記録は数秒で終わる。控えを送るのは、初めてだと本の大きさ（数十 MB）とネットワークしだいで数分
GIT_TIMEOUT_SECONDS = 120
PUSH_TIMEOUT_SECONDS = 900
BACKUP_STATE_FILE = "textbook-creator-backup.json"
FILE_COUNTS_FILE = "textbook-creator-file-counts.json"
REMOTE_NAME = "origin"
# git の設定に名前とメールがない Mac（と CI）でも記録できるようにする
FALLBACK_NAME = "Textbook Creator"
FALLBACK_EMAIL = "textbook-creator@localhost"
FIELD_SEPARATOR = "\x1f"
RECORD_SEPARATOR = "\x1e"


class GitBookVersioning:
    def __init__(self, paths: BookPaths) -> None:
        self.root = paths.root
        self.git_dir = paths.root / ".git"
        self.lock = FileStateLock.for_path(paths.root / ".versioning.lock")

    # ---- 記録 ----------------------------------------------------------------

    def record(
        self, message: str, *, allow_empty: bool = False, push: bool = True
    ) -> VersionEntry | None:
        with self.lock.hold():
            # 記録がまだない本は、今の中身をまるごと 1 件目にする（何の区切りだったかを添える）
            entry = self.prepare(f"{INITIAL_MESSAGE}（{message}）")
            if entry is None:
                entry = self.commit(message, allow_empty=allow_empty)
            if entry is not None and push:
                self.push_if_configured()
            return entry

    def prepare(self, first_message: str = INITIAL_MESSAGE) -> VersionEntry | None:
        """記録がなければ作り、それまでの本を 1 件目として記録する（その 1 件を返す）。

        .gitignore を今の規則にする。
        """
        if not (self.git_dir / "HEAD").exists():
            self.run(["git", "init", "--quiet", "--initial-branch", BACKUP_BRANCH, str(self.root)])
        gitignore = self.root / ".gitignore"
        expected = gitignore_text()
        if not gitignore.exists() or gitignore.read_text(encoding="utf-8") != expected:
            gitignore.write_text(expected, encoding="utf-8")
        if self.head() is None:
            return self.commit(first_message, allow_empty=True)
        return None

    def commit(self, message: str, *, allow_empty: bool) -> VersionEntry | None:
        self.git("add", "--all")
        self.forget_ignored()
        if not allow_empty and not self.git("status", "--porcelain").strip():
            return None
        arguments = ["commit", "--quiet", "--no-verify", "--message", message]
        if allow_empty:
            arguments.append("--allow-empty")
        self.git(*arguments)
        entries = self.read_entries(1)
        return entries[0] if entries else None

    def forget_ignored(self) -> None:
        """記録に入っているが、今の規則では入れないファイルを記録から外す（ファイルは消さない）。

        規則を足す前に記録に入ったもの（検証役の作業場所など。#201）が、次の記録から外れる。
        過去の記録には残る。
        """
        tracked = self.git("ls-files", "-z", "--cached", "--ignored", "--exclude-standard")
        paths = [path for path in tracked.split("\0") if path]
        if paths:
            self.git("rm", "--cached", "--quiet", "--ignore-unmatch", "--", *paths)

    def read_file(self, commit: str, relative_path: str) -> bytes | None:
        """記録 commit にあるファイルの中身。ないファイルは None（本のフォルダは読まない）。"""
        self.check_recorded(commit)
        if relative_path not in self.list_files(commit, relative_path):
            return None
        completed = subprocess.run(
            ["git", "cat-file", "blob", f"{commit}:{relative_path}"],
            cwd=self.root,
            capture_output=True,
            env=self.environment(),
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
        )
        if completed.returncode != 0:
            output = completed.stderr.decode("utf-8", errors="replace").strip()
            raise VersioningError(f"git cat-file が失敗しました：{output}")
        return completed.stdout

    def list_files(self, commit: str, directory: str) -> list[str]:
        """記録 commit で directory（ファイルの道でもよい）の下にあるファイルの道。"""
        self.check_recorded(commit)
        listed = self.git("ls-tree", "-r", "-z", "--name-only", commit, "--", directory)
        return sorted(path for path in listed.split("\0") if path)

    def check_recorded(self, commit: str) -> None:
        check_commit(commit)
        if self.head() is None or not self.is_recorded(commit):
            raise UnknownVersionError(f"この本の記録にありません：{commit}")

    def entries(self, limit: int = 50, after: str | None = None) -> list[VersionEntry]:
        if after is not None:
            check_commit(after)
        if self.head() is None:
            if after is not None:
                raise UnknownVersionError(f"この本の記録にありません：{after}")
            return []
        if after is not None and not self.is_recorded(after):
            raise UnknownVersionError(f"この本の記録にありません：{after}")
        return self.read_entries(limit, after)

    def parent_of(self, commit: str) -> str | None:
        self.check_recorded(commit)
        return self.rev_parse(f"{commit}^")

    def changed_paths(self, commit: str) -> list[str]:
        self.check_recorded(commit)
        listed = self.git(
            "diff-tree", "--root", "--no-commit-id", "-r", "-z", "--name-only", commit
        )
        return sorted(path for path in listed.split("\0") if path)

    def records_since(self, commit: str) -> int | None:
        try:
            check_commit(commit)
        except UnknownVersionError:
            return None
        if self.head() is None or not self.is_recorded(commit):
            return None
        return int(self.git("rev-list", "--count", f"{commit}..HEAD").strip() or 0)

    def is_recorded(self, commit: str) -> bool:
        """commit が今の記録（HEAD から辿れるもの）に入っているか。"""
        try:
            self.git("merge-base", "--is-ancestor", commit, "HEAD")
        except VersioningError:
            return False
        return True

    def export(self, commit: str, destination: Path) -> None:
        """記録 commit の中身を destination に取り出す（本のフォルダも記録も変えない。#318）。

        ループが記録しているあいだに呼んでもよい（git は記録済みの中身を読むだけ）。
        destination は空か、ないこと。記録にない commit は UnknownVersionError。
        """
        self.check_recorded(commit)
        if destination.exists() and any(destination.iterdir()):
            raise VersioningError(f"取り出す先が空ではありません：{destination}")
        destination.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="textbook-export-") as temporary:
            archive_path = Path(temporary) / "version.tar"
            self.git("archive", "--format=tar", f"--output={archive_path}", commit)
            with tarfile.open(archive_path) as archive:
                archive.extractall(destination, filter="data")

    def read_entries(self, limit: int, after: str | None = None) -> list[VersionEntry]:
        # after があれば、その記録から辿り、その記録そのものは飛ばす（ひとつ古いものから）
        start = ["--skip=1", after] if after is not None else []
        output = self.git(
            "log",
            f"--max-count={limit}",
            f"--format=%H{FIELD_SEPARATOR}%cI{FIELD_SEPARATOR}%s",
            *start,
        )
        headers = [line.split(FIELD_SEPARATOR, 2) for line in output.splitlines() if line.strip()]
        counts = self.file_counts([commit for commit, _, _ in headers])
        return [
            VersionEntry(
                commit=commit,
                recorded_at=recorded_at,
                message=message,
                files_changed=counts.get(commit, 0),
            )
            for commit, recorded_at, message in headers
        ]

    def file_counts(self, commits: list[str]) -> dict[str, int]:
        """記録ごとの変わったファイルの数。まだ数えていない記録だけ git で数え、残す。

        差分の計算は記録の数と本の大きさに比例して重い（50 件で数秒）。記録は変わらないので、
        一度数えた数はそのまま使える。
        """
        path = self.git_dir / FILE_COUNTS_FILE
        known: dict[str, int] = read_json(path) or {}
        missing = [commit for commit in commits if commit not in known]
        if missing:
            output = self.git(
                "log",
                "--no-walk=unsorted",
                f"--format={RECORD_SEPARATOR}%H",
                "--shortstat",
                *missing,
            )
            for block in output.split(RECORD_SEPARATOR):
                if not block.strip():
                    continue
                commit, _, stat = block.partition("\n")
                known[commit.strip()] = files_changed(stat)
            write_json_atomic(path, known)
        return {commit: known.get(commit, 0) for commit in commits}

    # ---- 控え ----------------------------------------------------------------

    def backup_status(self) -> BackupStatus:
        if self.head() is None:
            return BackupStatus()
        remote_url = self.remote_url()
        state = read_json(self.git_dir / BACKUP_STATE_FILE) or {}
        pushed = self.rev_parse(f"refs/remotes/{REMOTE_NAME}/{BACKUP_BRANCH}")
        if not remote_url:
            unpushed = 0
        elif pushed is None:
            unpushed = int(self.git("rev-list", "--count", "HEAD").strip() or 0)
        else:
            unpushed = int(self.git("rev-list", "--count", f"{pushed}..HEAD").strip() or 0)
        return BackupStatus(
            remote_url=remote_url,
            pushed_commit=pushed if remote_url else None,
            last_push_at=state.get("last_push_at"),
            last_error=state.get("last_error") if remote_url else None,
            unpushed=unpushed,
        )

    def set_remote(self, url: str) -> BackupStatus:
        url = check_remote_url(url)
        with self.lock.hold():
            self.prepare()
            current = self.remote_url()
            if not url:
                if current:
                    self.git("remote", "remove", REMOTE_NAME)
                write_json_atomic(self.git_dir / BACKUP_STATE_FILE, {})
                return self.backup_status()
            if current:
                if current != url:
                    self.git("remote", "set-url", REMOTE_NAME, url)
                    self.forget_pushed()
            else:
                self.git("remote", "add", REMOTE_NAME, url)
            self.push_if_configured()
            return self.backup_status()

    def push(self) -> BackupStatus:
        with self.lock.hold():
            if self.head() is not None:
                self.push_if_configured()
            return self.backup_status()

    def push_if_configured(self) -> None:
        """控えの先があれば送る。失敗しても止めず、失敗を残す（次に記録したときにまた送る）。"""
        if not self.remote_url():
            return
        state = read_json(self.git_dir / BACKUP_STATE_FILE) or {}
        try:
            self.run(
                self.git_command(
                    "push", "--quiet", REMOTE_NAME, f"HEAD:refs/heads/{BACKUP_BRANCH}"
                ),
                timeout=PUSH_TIMEOUT_SECONDS,
            )
        except VersioningError as error:
            state["last_error"] = str(error)
        else:
            # 送った先の印（origin/main）を、送った HEAD に合わせる
            self.git("update-ref", f"refs/remotes/{REMOTE_NAME}/{BACKUP_BRANCH}", "HEAD")
            state["last_push_at"] = now_iso()
            state["last_error"] = None
        write_json_atomic(self.git_dir / BACKUP_STATE_FILE, state)

    def forget_pushed(self) -> None:
        """控えの先を変えたので、前の先に送った印を消す。"""
        ref = f"refs/remotes/{REMOTE_NAME}/{BACKUP_BRANCH}"
        if self.rev_parse(ref) is not None:
            self.git("update-ref", "-d", ref)
        write_json_atomic(self.git_dir / BACKUP_STATE_FILE, {})

    def remote_url(self) -> str:
        if not (self.git_dir / "HEAD").exists():
            return ""
        completed = self.run_unchecked(self.git_command("remote", "get-url", REMOTE_NAME))
        return completed.stdout.strip() if completed.returncode == 0 else ""

    # ---- git ----------------------------------------------------------------

    def head(self) -> str | None:
        if not (self.git_dir / "HEAD").exists():
            return None
        return self.rev_parse("HEAD")

    def rev_parse(self, name: str) -> str | None:
        completed = self.run_unchecked(self.git_command("rev-parse", "--verify", "--quiet", name))
        if completed.returncode != 0:
            return None
        return completed.stdout.strip() or None

    def git(self, *arguments: str) -> str:
        return self.run(self.git_command(*arguments))

    def git_command(self, *arguments: str) -> list[str]:
        return ["git", *self.identity(), "-c", "commit.gpgsign=false", *arguments]

    def identity(self) -> list[str]:
        """git の設定に名前やメールがなければ、道具の名前で記録する。"""
        options: list[str] = []
        for key, fallback in (("user.name", FALLBACK_NAME), ("user.email", FALLBACK_EMAIL)):
            completed = self.run_unchecked(["git", "config", "--get", key])
            if completed.returncode != 0 or not completed.stdout.strip():
                options += ["-c", f"{key}={fallback}"]
        return options

    def run(self, command: list[str], timeout: int = GIT_TIMEOUT_SECONDS) -> str:
        """git を動かす。失敗したら、動かしたコマンドと git の出力を VersioningError にする。"""
        shown = shown_command(command)
        try:
            completed = self.run_unchecked(command, timeout=timeout)
        except subprocess.TimeoutExpired as error:
            raise VersioningError(f"{shown} が {timeout} 秒で終わりませんでした") from error
        if completed.returncode != 0:
            output = (completed.stderr or completed.stdout).strip()
            raise VersioningError(
                f"{shown} が失敗しました（終了コード {completed.returncode}）：{output}"
            )
        return completed.stdout

    def run_unchecked(
        self, command: list[str], timeout: int = GIT_TIMEOUT_SECONDS
    ) -> subprocess.CompletedProcess[str]:
        try:
            return subprocess.run(
                command,
                cwd=self.root,
                capture_output=True,
                text=True,
                env=self.environment(),
                timeout=timeout,
            )
        except FileNotFoundError as error:
            raise VersioningError("git が見つかりません（PATH に git がありません）") from error

    def environment(self) -> dict[str, str]:
        return {
            **os.environ,
            "GIT_DIR": str(self.git_dir),
            "GIT_WORK_TREE": str(self.root),
            "GIT_TERMINAL_PROMPT": "0",
            # 日本語のファイル名を「\346…」にせず、そのまま出す
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "core.quotepath",
            "GIT_CONFIG_VALUE_0": "false",
        }


def files_changed(stat: str) -> int:
    """--shortstat の「3 files changed, …」から、変わったファイルの数を読む。"""
    words = stat.split()
    for index, word in enumerate(words):
        if word.startswith("file") and index > 0 and words[index - 1].isdigit():
            return int(words[index - 1])
    return 0


def shown_command(command: list[str]) -> str:
    """失敗を伝えるときのコマンドの名前（git と、その下のコマンド。-c の設定は省く）。"""
    words = iter(command[1:])
    for word in words:
        if word == "-c":
            next(words, None)
        elif not word.startswith("-"):
            return f"git {word}"
    return "git"
