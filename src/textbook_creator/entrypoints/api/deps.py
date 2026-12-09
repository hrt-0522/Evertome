"""ルーターが共通に使うもの：サーバー 1 つぶんの部品（ApiContext）と、FastAPI の依存関係。

部品は create_app が app.state に置き、ルーターは Depends(api_context) で受け取る。
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from textbook_creator.application.services import BookServices
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.domain.book import Book
from textbook_creator.domain.ports import (
    AgentLogin,
    BackupRepositories,
    BookCatalog,
    SitePublisher,
)
from textbook_creator.entrypoints.api.jobs import TurnJobs
from textbook_creator.entrypoints.api.security import RequestGuard
from textbook_creator.workflow.runtime.reader import RunReader, shared_reader

# 画面のサーバーを起こし直すコマンド（launchd で常駐させているとき）
RESTART_SERVER = "launchctl kickstart -k gui/$(id -u)/local.textbook-creator.server"
SERVER_OUTDATED = (
    "画面のサーバーが、道具を更新する前の古いコードで動いています。サーバーを起こし直してください："
)


@dataclass
class ApiContext:
    catalog: BookCatalog
    supervisor: Supervisor
    guard: RequestGuard
    # 本のフォルダから保存の置き場と書き出しを組み立てる関数（bootstrap.py の open_book）
    open_book: Callable[[Path], BookServices]
    # 本のサイトを公開用リポジトリに置く口（bootstrap.py の make_publisher。#74）
    publisher: SitePublisher
    # エージェントが使うアプリ専用のログイン（bootstrap.py の make_login）
    login: AgentLogin
    # 本の控えを送る非公開リポジトリを作る口（bootstrap.py の make_backup_repositories。#100）
    backup_repositories: BackupRepositories
    intake_jobs: TurnJobs = field(
        default_factory=lambda: TurnJobs("要件定義のターンに失敗しました：%s")
    )
    chat_jobs: TurnJobs = field(
        default_factory=lambda: TurnJobs("チャットのターンに失敗しました：%s")
    )
    # サーバーが起動した時刻。これよりコードが新しければ、古いコードで動いている
    started_at: float = field(default_factory=time.time)

    def code_outdated(self) -> bool:
        """道具を更新したあと、このサーバーが更新前の古いコードのまま動いているか。"""
        return self.supervisor.code_changed_since(self.started_at)

    def services(self, book: Book) -> BookServices:
        return self.open_book(book.root)

    def book_or_404(self, book_id: str) -> Book:
        book = self.catalog.get(book_id)
        if book is None:
            raise HTTPException(404, f"本がありません：{book_id}")
        return book


def api_context(request: Request) -> ApiContext:
    return request.app.state.api


# ルーターの引数に書く形：ctx: Context
Context = Annotated[ApiContext, Depends(api_context)]


def check(request: Request) -> None:
    """状態を変える操作と、利用枠を使う操作を守る（送り元とトークン）。"""
    api_context(request).guard.check(request)


# 状態を変える操作に付ける依存関係
protected = [Depends(check)]


def reader_for(book_id: str, request: Request) -> RunReader:
    """本の実行を読む口（実行を読むルーターに渡す）。"""
    return shared_reader(api_context(request).book_or_404(book_id).paths.runs_dir)
