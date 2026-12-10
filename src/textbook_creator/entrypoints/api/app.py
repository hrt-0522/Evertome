"""画面のサーバー：画面の配信と、ルーターの組み立て。

既定は 127.0.0.1 だけで待ち受ける。全部の操作は入口の鍵で守る（#151。entrypoints/api/security.py）。
書き換える操作は、どの鍵が・いつ・何をしたかを監査の記録に残す。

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

from textbook_creator.application.api_keys import ApiKeys
from textbook_creator.application.jobs import fail_interrupted
from textbook_creator.application.services import BookServices
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.common.files import now_iso
from textbook_creator.domain.ports import (
    AgentLogin,
    ApiKeyRepository,
    AuditLog,
    BackupRepositories,
    BookCatalog,
    SitePublisher,
)
from textbook_creator.entrypoints.api.deps import (
    RESTART_SERVER,
    SERVER_OUTDATED,
    ApiContext,
    authorized,
    reader_for,
)
from textbook_creator.entrypoints.api.problems import (
    PROBLEM_RESPONSES,
    install_problem_handlers,
    problem_response,
)
from textbook_creator.entrypoints.api.routers import (
    api_keys,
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
from textbook_creator.entrypoints.api.security import SAFE_METHODS, RequestGuard, required_scope
from textbook_creator.entrypoints.api.version import API_PREFIX, API_VERSION

STATIC_DIR = Path(__file__).parent / "static"  # 画面（web/ をビルドしたもの）
# OpenAPI に載せる鍵の渡し方（操作ごとの security と x-required-scope は document_security で足す）
SECURITY_SCHEMES = {
    "bearer": {"type": "http", "scheme": "bearer", "description": "入口の鍵（Tauri・CLI・MCP）"},
    "session": {
        "type": "apiKey",
        "in": "cookie",
        "name": "textbook_session",
        "description": "画面のログインで受け取るクッキー（HttpOnly・SameSite=Strict）",
    },
}


def operation_id(route: APIRoute) -> str:
    """OpenAPI の operationId は関数の名前（ルーターをまたいで重ねない）。"""
    return route.name


def document_security(app: FastAPI) -> None:
    """操作ごとに、要る範囲（x-required-scope）と鍵の渡し方（security）を OpenAPI に書く。"""
    scopes = {
        route.name: required_scope(route) for route in app.routes if isinstance(route, APIRoute)
    }
    build_openapi = app.openapi

    def openapi() -> dict:
        if app.openapi_schema is not None:
            return app.openapi_schema
        document = build_openapi()
        document.setdefault("components", {})["securitySchemes"] = SECURITY_SCHEMES
        for item in document.get("paths", {}).values():
            for operation in item.values():
                scope = scopes.get(operation.get("operationId"))
                operation["x-required-scope"] = scope or "none"
                operation["security"] = [{"bearer": [scope]}, {"session": [scope]}] if scope else []
        app.openapi_schema = document
        return document

    app.openapi = openapi  # type: ignore[method-assign]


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
    key_store: ApiKeyRepository,
    audit: AuditLog,
) -> FastAPI:
    """画面のサーバー。

    open_book は、本のフォルダから保存の置き場と書き出しを組み立てる関数
    （entrypoints/bootstrap.py の open_book）。見回り（supervisor）は entrypoints/bootstrap.py の
    make_supervisor で組み立てる。publisher は本のサイトを公開用リポジトリに置く口
    （entrypoints/bootstrap.py の make_publisher）。agent_login はエージェントが使うアプリ専用の
    ログイン（entrypoints/bootstrap.py の make_login）。backup_repositories は本の控えを送る
    非公開リポジトリを作る口（entrypoints/bootstrap.py の make_backup_repositories。#100）。
    key_store は入口の鍵の置き場、audit は書き換える操作の記録
    （#151。bootstrap.py の make_access）。
    """
    guard = guard or RequestGuard(port=8765)
    context = ApiContext(
        library,
        supervisor,
        guard,
        open_book,
        publisher,
        agent_login,
        backup_repositories,
        keys=ApiKeys(key_store),
        audit=audit,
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
    async def only_allowed_hosts(request: Request, call_next):
        if not guard.check_host(request):
            return problem_response(421, "この名前では受け付けません")
        response = await call_next(request)
        if request.method not in SAFE_METHODS and request.url.path.startswith(API_PREFIX):
            key = getattr(request.state, "api_key", None)
            audit.append(
                {
                    "time": now_iso(),
                    "key_id": key.id if key else None,
                    "key_name": key.name if key else None,
                    "client": key.client if key else None,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                }
            )
        return response

    for router in (
        api_keys,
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
        app.include_router(
            router.router,
            prefix=API_PREFIX,
            responses=PROBLEM_RESPONSES,
            dependencies=authorized,
        )
    app.include_router(
        run_router(reader_for),
        prefix=f"{API_PREFIX}/books/{{book_id}}",
        responses=PROBLEM_RESPONSES,
        dependencies=authorized,
    )
    document_security(app)

    # ---- 画面 -------------------------------------------------------------------

    index_path = static_dir / "index.html"

    def index() -> HTMLResponse:
        if not index_path.exists():
            # 古いサーバーは、更新で場所が変わった画面を探していることがある
            if context.code_outdated():
                return HTMLResponse(f"{SERVER_OUTDATED}{RESTART_SERVER}")
            return HTMLResponse("画面がビルドされていません（web で npm run build）")
        html = index_path.read_text(encoding="utf-8")
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    app.add_api_route("/", index, methods=["GET"], include_in_schema=False)
    app.add_api_route("/index.html", index, methods=["GET"], include_in_schema=False)
    if (static_dir / "assets").exists():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

    return app
