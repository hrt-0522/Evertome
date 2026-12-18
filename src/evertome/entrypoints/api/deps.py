"""ルーターが共通に使うもの：サーバー 1 つぶんの部品（ApiContext）と、FastAPI の依存関係。

部品は create_app が app.state に置き、ルーターは Depends(api_context) で受け取る。
"""

import time
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request
from fastapi.routing import APIRoute

from evertome.delivery.application.deployments import Delivery
from evertome.entrypoints.api.jobs import JobLane
from evertome.entrypoints.api.problems import ApiProblem
from evertome.entrypoints.api.security import (
    PROTECTED_RESOURCE_PATH,
    SAFE_METHODS,
    SESSION_COOKIE,
    RequestGuard,
    required_scope,
)
from evertome.entrypoints.evaluating import Evaluations
from evertome.evaluation.adapters.problem_sets import PackagedProblemSets
from evertome.evaluation.domain.problem_sets import ProblemSetLibrary
from evertome.generation.application.events import ChangeWatcher, EventLog
from evertome.generation.application.jobs import LEASE_SECONDS, JobBoard
from evertome.generation.application.services import BookServices
from evertome.generation.application.sessions import PendingLogins, Sessions
from evertome.generation.application.supervisor import Supervisor
from evertome.generation.domain.auth import InvalidTokenError, Principal
from evertome.generation.domain.book import Book
from evertome.generation.domain.jobs import JobKind
from evertome.generation.domain.models import Candidate
from evertome.generation.domain.ports import (
    AgentLogin,
    AuditLog,
    BackupRepositories,
    BookCatalog,
    BrowserLogin,
    JobQueue,
    TokenVerifier,
)
from evertome.observability.domain.ports import DailyUsageQuery
from evertome.workflow.runtime.reader import RunReader, shared_reader

# 同じ本で 1 つずつ動かす仕事の列（どれかが動いていれば、次の仕事は 409）
INTAKE_LANE: tuple[JobKind, ...] = (
    "intake_turn",
    "requirements_assessment",
    "requirements_update",
)
CHAT_LANE: tuple[JobKind, ...] = ("chat_turn",)
EVALUATION_LANE: tuple[JobKind, ...] = ("llm_evaluation",)
# 公開・戻す・控え（どれも本の記録と公開用リポジトリに git で書くので、本ごとに 1 つずつ。#269）
DELIVERY_LANE: tuple[JobKind, ...] = ("publish", "rollback", "backup_repository", "backup_push")
# どちらも修正項目を足すので、同じ本で 1 つずつ動かす
IMPORT_LANE: tuple[JobKind, ...] = ("ledger_triage", "check_import")

# 画面のサーバーを起こし直すコマンド（launchd で常駐させているとき）
RESTART_SERVER = "launchctl kickstart -k gui/$(id -u)/local.evertome.server"
SERVER_OUTDATED = (
    "画面のサーバーが、道具を更新する前の古いコードで動いています。サーバーを起こし直してください："
)


async def offline_models() -> tuple[tuple[Candidate, ...], dict[str, str]]:
    return (), {"claude": "未接続", "codex": "未接続"}


@dataclass
class ApiContext:
    catalog: BookCatalog
    supervisor: Supervisor
    guard: RequestGuard
    # 本のフォルダから保存の置き場と書き出しを組み立てる関数（bootstrap.py の open_book）
    open_book: Callable[[Path], BookServices]
    # 配布の基盤の部品：公開用リポジトリ・成果物の置き場・配布の記録
    # （bootstrap.py の make_delivery。#74・#319）
    delivery: Delivery
    # エージェントが使うアプリ専用のログイン（bootstrap.py の make_login）
    login: AgentLogin
    # 本の控えを送る非公開リポジトリを作る口（bootstrap.py の make_backup_repositories。#100）
    backup_repositories: BackupRepositories
    # アクセストークンを確かめる口（#151。ADR 0044）と、書き換える操作の記録
    verifier: TokenVerifier
    audit: AuditLog
    # 外から開いた画面のログイン（BFF。#283）。提供元の画面のクライアントがなければ None
    browser_login: BrowserLogin | None = None
    # 評価の基盤の部品：採点の記録の置き場と、LLM の採点役の Claude（bootstrap.py の
    # make_evaluations。#346）。create_app が必ず入れる
    evaluations: Evaluations | None = None
    # 本をまたいだ費用の問い合わせ（観測の基盤。#534）。create_app が必ず入れる
    usage: DailyUsageQuery | None = None
    # 問題のセット（モデルを比べるための決まった要件書。#523）。既定は道具に同梱したもの
    problem_sets: ProblemSetLibrary = field(default_factory=PackagedProblemSets)
    discover: Callable[[], Coroutine[Any, Any, tuple[tuple[Candidate, ...], dict[str, str]]]] = (
        offline_models
    )
    # 画面のログインのセッション（クッキーの ID → だれか）と、ログインの途中の状態
    sessions: Sessions = field(default_factory=Sessions)
    pending_logins: PendingLogins = field(default_factory=PendingLogins)
    # 仕事（長い処理）を受け付けて列に積むもの（#149・#270）。列ごとに、同じ本で 1 つずつ動かす。
    # 動かすのはワーカー（entrypoints/worker.py）。create_app が必ず入れる
    jobs: JobBoard | None = None
    job_queue: JobQueue | None = None  # 仕事の列（ワーカーが動いているかも、ここで見る）
    intake_jobs: JobLane = field(init=False)  # 要件定義のターン・見積もり・設計書の書き換え
    chat_jobs: JobLane = field(init=False)  # チャット欄のターン
    evaluation_jobs: JobLane = field(init=False)  # LLM の採点（#346）
    delivery_jobs: JobLane = field(init=False)  # 公開・戻す・控え（#269）
    import_jobs: JobLane = field(init=False)  # 台帳の振り分け・機械の検査の取り込み（#269）
    # 変化のイベント（#150）。見回り役が本のフォルダの変化を見て、イベントの列に出す
    events: EventLog = field(default_factory=EventLog)
    watcher: ChangeWatcher = field(init=False)
    # サーバーが起動した時刻。これよりコードが新しければ、古いコードで動いている
    started_at: float = field(default_factory=time.time)

    def __post_init__(self) -> None:
        if self.browser_login is not None and self.sessions.renew is None:
            self.sessions.renew = self.renew_session
        assert self.jobs is not None, "create_app が仕事の受け付け（JobBoard）を入れる"
        self.intake_jobs = JobLane(self.jobs, INTAKE_LANE, self.services_by_id)
        self.chat_jobs = JobLane(self.jobs, CHAT_LANE, self.services_by_id)
        self.evaluation_jobs = JobLane(self.jobs, EVALUATION_LANE, self.services_by_id)
        self.delivery_jobs = JobLane(self.jobs, DELIVERY_LANE, self.services_by_id)
        self.import_jobs = JobLane(self.jobs, IMPORT_LANE, self.services_by_id)
        self.watcher = ChangeWatcher(
            self.events,
            self.catalog,
            probe_for=lambda book: self.services(book).changes,
            server_state=self.server_state,
        )

    @property
    def board(self) -> JobBoard:
        assert self.jobs is not None
        return self.jobs

    def renew_session(self, refresh_token: str) -> tuple[Principal, int, str]:
        """BFF のセッションのアクセストークンを取り直し、確かめる（Sessions が期限に呼ぶ）。"""
        assert self.browser_login is not None
        tokens = self.browser_login.refresh(refresh_token)
        return self.verifier.verify(tokens.access_token), tokens.expires_in, tokens.refresh_token

    def server_state(self) -> dict[str, object]:
        """server.updated を出すかを決める、サーバーの様子（古いコードか・ワーカー・ログイン）。"""
        return {
            "code_outdated": self.code_outdated(),
            "worker_running": self.worker_running(),
            "login": self.login.status(),
        }

    def worker_running(self) -> bool:
        """仕事を動かすワーカーが、借りる期限の中で印を打っているか（#270）。"""
        if self.job_queue is None:
            return False
        return bool(self.job_queue.alive_workers(time.time(), LEASE_SECONDS))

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


def authenticate(ctx: ApiContext, request: Request) -> tuple[Principal | None, bool]:
    """だれの要求かと、それがクッキーで来たか。Authorization が付いていて確かめられなければ 401。"""
    authorization = request.headers.get("authorization", "")
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise unauthenticated(
                request, "Authorization は Bearer のアクセストークンで送ってください"
            )
        try:
            return ctx.verifier.verify(token.strip()), False
        except InvalidTokenError as error:
            raise unauthenticated(
                request, f"アクセストークンを確かめられません：{error}"
            ) from error
    session_id = request.cookies.get(SESSION_COOKIE, "")
    return (ctx.sessions.get(session_id) if session_id else None), True


def unauthenticated(request: Request, detail: str) -> ApiProblem:
    """401。MCP などのクライアントが提供元を探せるよう、資源のメタデータの場所を付ける
    （RFC 9728）。"""
    metadata = str(request.base_url).rstrip("/") + PROTECTED_RESOURCE_PATH
    challenge = f'Bearer resource_metadata="{metadata}"'
    return ApiProblem(401, "unauthenticated", detail, {"WWW-Authenticate": challenge})


def authorize(request: Request) -> None:
    """だれの要求かを確かめ、操作に要る範囲を持っているかを見る（全部の操作に付ける）。"""
    ctx = api_context(request)
    route = request.scope.get("route")
    scope = required_scope(route) if isinstance(route, APIRoute) else "read"
    principal, by_cookie = authenticate(ctx, request)
    request.state.principal = principal
    if scope is None:
        return
    if principal is None:
        raise unauthenticated(
            request, "ログインしていません（Authorization: Bearer か、画面のログイン）"
        )
    if by_cookie and request.method not in SAFE_METHODS:
        origin = request.headers.get("origin", "")
        if not ctx.guard.origin_allowed(origin):
            raise ApiProblem(403, "foreign_origin", "ほかのサイトからの操作は受け付けません")
    if not principal.allows(scope):
        raise ApiProblem(403, "insufficient_scope", f"{scope} の範囲がありません")


def current_principal(request: Request) -> Principal:
    principal = getattr(request.state, "principal", None)
    if principal is None:
        raise unauthenticated(request, "ログインしていません")
    return principal


# 全部の操作に付ける依存関係（app.py がルーターを組み込むときに付ける）
authorized = [Depends(authorize)]


def reader_for(book_id: str, request: Request) -> RunReader:
    """本の実行を読む口（実行を読むルーターに渡す）。"""
    return shared_reader(api_context(request).book_or_404(book_id).paths.runs_dir)
