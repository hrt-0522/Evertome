"""本のバージョンの記録（#86）の手順：区切りで記録する、画面に記録と控えの状態を出す、控えの先を決める。

規則（記録に入れないもの・記録の 1 件・控えの状態）は domain/versioning.py、
git での記録は adapters/versioning。

控えの先は、本を作ったときに book-<公開用の名前> の非公開リポジトリを作って決める（#100）。

区切り（どれも、そのときの本のフォルダの中身をまるごと記録する）：
- ループを始める前と止まったあと（画面で直したことも、ここで残る）
- 要件書のバージョンの確定、設計書のバージョンの確定
- 章の試行の結果（合格・不合格・要確認）、仕上げを終えたこと
- 修正項目の結果（直した・見送り・要確認、章の書き直し）
- テスト公開と公開（中身が同じでも、公開した時点として残す）

記録の前に、見に行ったリンクの記録（research/。#168）に生ログの増えた分を足す。生ログは記録に
入らないので、ここで要るところを残す。

記録や控えに失敗しても、ループと画面の操作は止めない（ログに残し、控えの失敗は画面に出す）。
"""

import logging
from typing import Any

from textbook_creator.application.etags import StaleError, etag_of_bytes
from textbook_creator.application.link_visits import refresh_quietly
from textbook_creator.application.services import BookServices
from textbook_creator.domain.ports import BackupRepositories
from textbook_creator.domain.versioning import (
    BackupStatus,
    VersionEntry,
    backup_repository_name,
)

logger = logging.getLogger(__name__)

MESSAGE_LIMIT = 72  # 1 行目に入れる、修正項目の問題の長さ


def record_version(
    services: BookServices, message: str, *, allow_empty: bool = False, push: bool = True
) -> VersionEntry | None:
    """今の本を記録する。失敗してもループを止めないよう、例外はログに残して None を返す。"""
    refresh_quietly(services)
    try:
        return services.versioning.record(message, allow_empty=allow_empty, push=push)
    except Exception:
        logger.exception("本のバージョンを記録できませんでした：%s", message)
        return None


def shorten(text: str, limit: int = MESSAGE_LIMIT) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


# ---- 記録のメッセージ（1 行目に、何をしたかを日本語で書く） ----


def loop_started_message(graph: str) -> str:
    return f"ループを始める（{graph}）"


def loop_stopped_message(graph: str) -> str:
    return f"ループが止まった時点の本を残す（{graph}）"


def requirements_message(version: int) -> str:
    return f"要件書のバージョン {version} を確定する"


def design_message(design_version: str) -> str:
    return f"設計書 {design_version} を確定する"


def chapter_message(chapter_id: str, title: str, status_label: str, attempts: int) -> str:
    return f"{chapter_id}（{shorten(title, 40)}）を書く：{status_label}（試行 {attempts} 回目）"


def finish_message(fixed: int, candidates: int) -> str:
    return f"仕上げを終える（直した指摘 {fixed} 件、修正項目の候補 {candidates} 件）"


def revision_message(item_id: str, problem: str, outcome: str) -> str:
    return f"修正項目 {item_id}：{outcome}：{shorten(problem)}"


def publish_message(target_label: str, branch: str) -> str:
    return f"{target_label}する（公開用リポジトリの {branch}）"


# ---- API（記録の一覧と控え） ----


class StaleBackupError(StaleError):
    """渡された印が今の控えの先と合わない（読んだあとに、ほかで控えの先が変えられた）。"""


def version_page(
    services: BookServices, after: str | None, limit: int
) -> tuple[list[VersionEntry], str | None]:
    """新しい順の記録を limit 件と、続きがあれば次に after に渡す記録の commit。

    after がこの本の記録になければ UnknownVersionError。
    """
    entries = services.versioning.entries(limit + 1, after)
    if len(entries) > limit:
        return entries[:limit], entries[limit - 1].commit
    return entries, None


def backup_etag(status: BackupStatus) -> str:
    """控えの先の印（HTTP の ETag の形）。控えの先を変えるときに、読んだあとに
    ほかで変えられていないかを確かめるのに使う。送った状態（unpushed など）は入れない。"""
    return etag_of_bytes(status.remote_url.encode())


def check_backup_etag(services: BookServices, expected_etag: str | None) -> None:
    """渡された印が今の控えの先と合わなければ StaleBackupError（None なら確かめない）。"""
    if expected_etag is not None and expected_etag != backup_etag(
        services.versioning.backup_status()
    ):
        raise StaleBackupError(
            "控えの先は、読んだあとにほかで変えられました。読み直してから変えてください"
        )


def backup_view(services: BookServices) -> dict[str, Any]:
    """控えの状態と、その印。"""
    status = services.versioning.backup_status()
    return {**status.to_json(), "etag": backup_etag(status)}


def set_backup_remote(
    services: BookServices, url: str, expected_etag: str | None = None
) -> dict[str, Any]:
    """控えを送る先を決め、すぐに送る。

    expected_etag を渡したら、今の印と合わなければ StaleBackupError（何も変えない）。
    URL が規則に合わなければ ValueError。
    """
    check_backup_etag(services, expected_etag)
    services.versioning.set_remote(url)
    return backup_view(services)


def create_backup_repository(
    services: BookServices,
    repositories: BackupRepositories,
    slug: str,
    expected_etag: str | None = None,
) -> dict[str, Any]:
    """book-<公開用の名前> の非公開リポジトリを用意し、控えの先にしてすぐ送る（#100）。

    expected_etag を渡したら、作る前に今の印と比べ、合わなければ StaleBackupError。
    作れなければ BackupRepositoryError（どちらも控えの先は変えない）。
    """
    check_backup_etag(services, expected_etag)
    url = repositories.ensure(backup_repository_name(slug))
    return set_backup_remote(services, url, expected_etag)


def push_quietly(services: BookServices) -> None:
    """控えに送る。失敗しても止めない（失敗は控えの状態に出る）。"""
    try:
        services.versioning.push()
    except Exception:
        logger.exception("本のバージョンの控えを送れませんでした")


def push_backup(services: BookServices) -> dict[str, Any]:
    """まだ送っていない記録を控えに送る（失敗は控えの状態に出る）。"""
    services.versioning.push()
    return backup_view(services)
