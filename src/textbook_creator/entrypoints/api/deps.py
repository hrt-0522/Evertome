"""ルーターが共通に使うもの：サーバー 1 つぶんの部品（ApiContext）と、FastAPI の依存関係。

部品は create_app が app.state に置き、ルーターは Depends(api_context) で受け取る。
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from textbook_creator.application.events import ChangeWatcher, EventLog
from textbook_creator.application.jobs import JobRunner
from textbook_creator.application.services import BookServices
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.domain.book import Book
from textbook_creator.domain.jobs import JobKind
from textbook_creator.domain.ports import (
    AgentLogin,
    BackupRepositories,
    BookCatalog,
    SitePublisher,
)
from textbook_creator.entrypoints.api.jobs import JobLane
from textbook_creator.entrypoints.api.security import RequestGuard
from textbook_creator.workflow.runtime.reader import RunReader, shared_reader

# 同じ本で 1 つずつ動かす仕事の列（どれかが動いていれば、次の仕事は 409）
INTAKE_LANE: tuple[JobKind, ...] = (
    "intake_turn",
    "requirements_assessment",
    "requirements_update",
)
CHAT_LANE: tuple[JobKind, ...] = ("chat_turn",)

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
    # 仕事（長い処理）を受け付けて裏で動かすもの（#149）。列ごとに、同じ本で 1 つずつ動かす
    jobs: JobRunner = field(default_factory=JobRunner)
    intake_jobs: JobLane = field(init=False)  # 要件定義のターン・見積もり・設計書の書き換え
    chat_jobs: JobLane = field(init=False)  # チャット欄のターン
    # 変化のイベント（#150）。見回り役が本のフォルダの変化を見て、イベントの列に出す
    events: EventLog = field(default_factory=EventLog)
    watcher: ChangeWatcher = field(init=False)
    # サーバーが起動した時刻。これよりコードが新しければ、古いコードで動いている
    started_at: float = field(default_factory=time.time)

    def __post_init__(self) -> None:
        self.intake_jobs = JobLane(self.jobs, INTAKE_LANE, self.services_by_id)
        self.chat_jobs = JobLane(self.jobs, CHAT_LANE, self.services_by_id)
        self.watcher = ChangeWatcher(
            self.events,
            self.catalog,
            probe_for=lambda book: self.services(book).changes,
            server_state=self.server_state,
        )

    def server_state(self) -> dict[str, object]:
        """server.updated を出すかを決める、サーバーの様子（古いコードか・アプリのログイン）。"""
        return {"code_outdated": self.code_outdated(), "login": self.login.status()}

    def services_by_id(self, book_id: str) -> BookServices:
        return self.services(self.book_or_404(book_id))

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
