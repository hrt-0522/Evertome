"""本のバージョンの記録（#86）の規則：記録に入れないもの、記録の 1 件、控えの状態。

本ごとに git のリポジトリを作り（books/<本>/.git）、区切りのたびに道具が記録する。
控えとして、本ごとの非公開の GitHub リポジトリにも送る。リポジトリは、本を作ったときに道具が
book-<公開用の名前> の名前で作って送り先にする（#100）。画面で URL を入れて決めることもできる。
道具のリポジトリは books/ を入れないので、本の記録は道具の記録と混ざらない。
"""

import re
from dataclasses import dataclass
from typing import Any

# 記録に入れないもの（本のフォルダからの場所）。どれも作り直せるか、読み返さない生ログ
IGNORED_PATHS: tuple[tuple[str, str], ...] = (
    ("/runs/", "ループの実行の記録（トレース・チェックポイント・ログ）"),
    ("/jobs/", "仕事（長い処理）の記録"),
    ("/site/", "書き出した本（原稿・図・コードから作り直せる）"),
    ("/write/site_preview/", "取り込んだ本の書き出しと機械の検査"),
    ("/write/stages/", "動く図の検査で撮った画像（設計から作り直せる）"),
    ("/requirements/sessions/", "要件定義のセッションの生ログ"),
    ("/chat/sessions/", "チャット欄のセッションの生ログ"),
    ("/.claude/", "エージェントの作業用の設定"),
    # 検証役の出力（verify/<章>/ のログや JSON）は合否と本文の値の証拠なので残す（#201）
    ("/verify/env/", "コードの検証役の環境（仮想環境など。作り直せる）"),
    ("/verify/work/", "コードの検証役の作業場所（学習のチェックポイントやデータ。作り直せる）"),
    ("*.lock", "書き換えのときのロック"),
    (".DS_Store", "Finder が作るファイル"),
)


def gitignore_text() -> str:
    """本のフォルダに置く .gitignore の中身（道具が書く。手で直しても次の記録で戻る）。"""
    lines = ["# Evertome が書くファイル（#86）。記録に入れないもの"]
    for pattern, reason in IGNORED_PATHS:
        lines.append(f"# {reason}")
        lines.append(pattern)
    return "\n".join(lines) + "\n"


# バージョンの記録がまだない本を、初めて記録するときの 1 件目（それまでの本をまとめて入れる）
INITIAL_MESSAGE = "これまでの本をバージョンの記録に入れる"

# 控えを送る先のブランチ
BACKUP_BRANCH = "main"

REMOTE_RULE = (
    "控えのリポジトリの URL は https://github.com/<持ち主>/<名前>.git か "
    "git@github.com:<持ち主>/<名前>.git の形で入れてください"
)


# 控えのリポジトリの名前の頭（book-devops のように、公開用の名前を続ける。#100）
BACKUP_REPOSITORY_PREFIX = "book-"


class VersioningError(Exception):
    """バージョンの記録（git）が失敗した。メッセージに git の出力を含む。"""


class BackupRepositoryError(Exception):
    """控えのリポジトリを作れなかった。

    gh がない、ログインしていない、同じ名前の公開リポジトリがある、など。
    """


class UnknownVersionError(ValueError):
    """渡された記録（commit）が、この本の記録にない。"""


# 記録の commit の書き方（git の SHA-1 か SHA-256 の 16 進）。git に渡す前に確かめる
COMMIT_PATTERN = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


def check_commit(commit: str) -> str:
    """記録の commit の書き方を確かめる。合わなければ UnknownVersionError。"""
    if not COMMIT_PATTERN.match(commit):
        raise UnknownVersionError(f"記録の commit の書き方ではありません：{commit[:80]}")
    return commit


def backup_repository_name(slug: str) -> str:
    """公開用の名前から、控えのリポジトリの名前を作る（例：devops → book-devops）。"""
    return f"{BACKUP_REPOSITORY_PREFIX}{slug}"


def check_remote_url(url: str) -> str:
    """控えのリポジトリの URL を確かめ、前後の空白を除いたものを返す。空は「控えを送らない」。

    合わなければ ValueError。
    """
    url = url.strip()
    if not url:
        return ""
    if any(character.isspace() for character in url):
        raise ValueError(REMOTE_RULE)
    if not url.startswith(("https://", "git@", "ssh://", "file://")):
        raise ValueError(REMOTE_RULE)
    return url


@dataclass(frozen=True)
class VersionEntry:
    """記録の 1 件（git の 1 コミット）。"""

    commit: str
    recorded_at: str  # ISO 8601
    message: str
    files_changed: int = 0

    def to_json(self) -> dict[str, Any]:
        return {
            "commit": self.commit,
            "short": self.commit[:7],
            "recorded_at": self.recorded_at,
            "message": self.message,
            "files_changed": self.files_changed,
        }


@dataclass(frozen=True)
class BackupStatus:
    """控え（GitHub の非公開リポジトリ）の状態。

    remote_url が空なら控えを送らない（記録は手元にだけ残る）。
    pushed は最後に送ったコミット、unpushed はまだ送っていない記録の数。
    """

    remote_url: str = ""
    pushed_commit: str | None = None
    last_push_at: str | None = None
    last_error: str | None = None
    unpushed: int = 0

    def to_json(self) -> dict[str, Any]:
        return {
            "remote_url": self.remote_url,
            "pushed_commit": self.pushed_commit,
            "last_push_at": self.last_push_at,
            "last_error": self.last_error,
            "unpushed": self.unpushed,
        }
