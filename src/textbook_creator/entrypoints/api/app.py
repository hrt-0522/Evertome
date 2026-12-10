"""画面のサーバー：画面の配信と、ルーターの組み立て。

127.0.0.1 だけで待ち受ける。利用枠を使う操作（Start、要件定義の対話、作る）と、
状態を変える操作は、すべて RequestGuard（送り元とトークン）で守る。

部品（本の一覧・見回り・本ごとの置き場の組み立て）は外から受け取る。組み立ては
entrypoints/bootstrap.py と entrypoints/cli.py の serve。ここからは adapters を import しない。
"""

import asyncio
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles

from textbook_creator.application.jobs import fail_interrupted
from textbook_creator.application.services import BookServices
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.domain.ports import (
    AgentLogin,
    BackupRepositories,
    BookCatalog,
    SitePublisher,
)
from textbook_creator.entrypoints.api.deps import (
    RESTART_SERVER,
    SERVER_OUTDATED,
    ApiContext,
    reader_for,
)
from textbook_creator.entrypoints.api.problems import (
    PROBLEM_RESPONSES,
    install_problem_handlers,
    problem_response,
)
from textbook_creator.entrypoints.api.routers import (
    books,
    chat,
    events,
    finish,
    intake,
    jobs,
    ledger,
    links,
    login,
    publish,
    revisions,
    versions,
)
from textbook_creator.entrypoints.api.routers.runs import run_router
from textbook_creator.entrypoints.api.security import RequestGuard
from textbook_creator.entrypoints.api.version import API_PREFIX, API_VERSION

STATIC_DIR = Path(__file__).parent / "static"  # 画面（web/ をビルドしたもの）
TOKEN_PLACEHOLDER = "__TEXTBOOK_TOKEN__"


def operation_id(route: APIRoute) -> str:
    """OpenAPI の operationId は関数の名前（ルーターをまたいで重ねない）。"""
    return route.name


def create_app(
    library: BookCatalog,
    supervisor: Supervisor,
    guard: RequestGuard | None = None,
    poll_seconds: float = 1.0,
    supervise: bool = True,
    static_dir: Path = STATIC_DIR,
    *,
    open_book: Callable[[Path], BookServices],
    publisher: SitePublisher,
    agent_login: AgentLogin,
    backup_repositories: BackupRepositories,
) -> FastAPI:
    """画面のサーバー。

    open_book は、本のフォルダから保存の置き場と書き出しを組み立てる関数
    （entrypoints/bootstrap.py の open_book）。見回り（supervisor）は entrypoints/bootstrap.py の
    make_supervisor で組み立てる。publisher は本のサイトを公開用リポジトリに置く口
    （entrypoints/bootstrap.py の make_publisher）。agent_login はエージェントが使うアプリ専用の
    ログイン（entrypoints/bootstrap.py の make_login）。backup_repositories は本の控えを送る
    非公開リポジトリを作る口（entrypoints/bootstrap.py の make_backup_repositories。#100）。
    """
    guard = guard or RequestGuard(port=8765)
    context = ApiContext(
        library, supervisor, guard, open_book, publisher, agent_login, backup_repositories
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # 前にサーバーが落ちたとき、考えている途中の印が残っていれば消す
        # （要件定義とチャット欄の対話は、このサーバーの中でしか動かない）
        # 仕事も同じで、途中だったものは失敗にする（#149）
        for book in library.books():
            services = context.services(book)
            services.intake.busy_path.unlink(missing_ok=True)
            services.chat.busy_path.unlink(missing_ok=True)
            fail_interrupted(services)
        tasks = [asyncio.create_task(context.watcher.run_forever(poll_seconds))]
        if supervise:
            tasks.append(asyncio.create_task(supervisor.run_forever()))
        yield
        for task in tasks:
            task.cancel()

    app = FastAPI(
        title="Textbook Creator",
        version=API_VERSION,
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
        redoc_url=None,
        lifespan=lifespan,
        # operation_id は関数の名前にそろえる
        # （CLI のコマンド名・MCP の道具の名前の元。docs/design/api.md 2 節）
        generate_unique_id_function=operation_id,
    )
    app.state.api = context
    install_problem_handlers(app)

    @app.middleware("http")
    async def only_local_hosts(request: Request, call_next):
        if not guard.check_host(request):
            return problem_response(421, "この名前では受け付けません")
        return await call_next(request)

    for router in (
        books,
        intake,
        jobs,
        events,
        finish,
        revisions,
        chat,
        ledger,
        links,
        login,
        publish,
        versions,
    ):
        app.include_router(router.router, prefix=API_PREFIX, responses=PROBLEM_RESPONSES)
    app.include_router(
        run_router(reader_for),
        prefix=f"{API_PREFIX}/books/{{book_id}}",
        responses=PROBLEM_RESPONSES,
    )

    # ---- 画面 -------------------------------------------------------------------

    index_path = static_dir / "index.html"

    def index() -> HTMLResponse:
        if not index_path.exists():
            # 古いサーバーは、更新で場所が変わった画面を探していることがある
            if context.code_outdated():
                return HTMLResponse(f"{SERVER_OUTDATED}{RESTART_SERVER}")
            return HTMLResponse("画面がビルドされていません（web で npm run build）")
        html = index_path.read_text(encoding="utf-8").replace(TOKEN_PLACEHOLDER, guard.token)
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    app.add_api_route("/", index, methods=["GET"], include_in_schema=False)
    app.add_api_route("/index.html", index, methods=["GET"], include_in_schema=False)
    if (static_dir / "assets").exists():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

    return app
