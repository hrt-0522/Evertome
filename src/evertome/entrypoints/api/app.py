"""画面のサーバー：画面の配信と、ルーターの組み立て。

既定は 127.0.0.1 だけで待ち受ける。全部の操作は ID 提供元のアクセストークンか画面のクッキーで守る
（#151、ADR 0044。entrypoints/api/security.py）。
書き換える操作は、だれが・いつ・何をしたかを監査の記録に残す。

部品（本の一覧・見回り・本ごとの置き場の組み立て）は外から受け取る。組み立ては
entrypoints/bootstrap.py と entrypoints/cli.py の serve。ここからは adapters を import しない。
"""

import asyncio
import re
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from starlette.convertors import Convertor, register_url_convertor

from evertome.common.files import now_iso
from evertome.delivery.application.deployments import Delivery
from evertome.entrypoints import worker as job_worker
from evertome.entrypoints.api.book_pages import LAB_PREFIX, LabFile, lab_router, no_lab_file
from evertome.entrypoints.api.deps import (
    RESTART_SERVER,
    SERVER_OUTDATED,
    ApiContext,
    authorized,
    reader_for,
)
from evertome.entrypoints.api.problems import (
    PROBLEM_RESPONSES,
    install_problem_handlers,
    problem_response,
)
from evertome.entrypoints.api.routers import (
    books,
    chapters,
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
    session,
    traces,
    versions,
)
from evertome.entrypoints.api.routers import evaluations as evaluation_routes
from evertome.entrypoints.api.routers import experiments as experiment_routes
from evertome.entrypoints.api.routers import status as status_routes
from evertome.entrypoints.api.routers import usage as usage_routes
from evertome.entrypoints.api.routers.runs import run_router
from evertome.entrypoints.api.security import (
    PROTECTED_RESOURCE_PATH,
    SAFE_METHODS,
    RequestGuard,
    required_scope,
)
from evertome.entrypoints.api.version import API_PREFIX, API_VERSION
from evertome.entrypoints.evaluating import Evaluations
from evertome.entrypoints.web_build import INSTALLED_DIR, screen_dir
from evertome.evaluation.adapters.duckdb_queries import ScoreQueries
from evertome.evaluation.adapters.run_store import JsonlRunStore
from evertome.generation.application.chat.context import MANUAL_DIR
from evertome.generation.application.jobs import JobBoard
from evertome.generation.application.services import BookServices
from evertome.generation.application.supervisor import Supervisor
from evertome.generation.domain.ports import (
    AgentLogin,
    AuditLog,
    BackupRepositories,
    BookCatalog,
    BrowserLogin,
    JobQueue,
    TokenVerifier,
)
from evertome.observability.adapters.duckdb_queries import UsageQueries
from evertome.observability.domain.ports import DailyUsageQuery

# Release から受け取った画面の置き場（clients/web をビルドしたもの。#495・#496）
STATIC_DIR = INSTALLED_DIR
# 画面を返さないパスの頭（API・画面のファイル・OAuth の決まった場所・掲載コードの実行環境）
SERVER_ONLY_PREFIXES = ("api", "assets", ".well-known", LAB_PREFIX)


class ScreenPathConvertor(Convertor[str]):
    """画面の場所のパス。SERVER_ONLY_PREFIXES で始まるパスには当てはまらない。"""

    regex = (
        "(?!(?:" + "|".join(re.escape(prefix) for prefix in SERVER_ONLY_PREFIXES) + ")(?:/|$)).*"
    )

    def convert(self, value: str) -> str:
        return value

    def to_string(self, value: str) -> str:
        return value


register_url_convertor("screen_path", ScreenPathConvertor())
# OpenAPI に載せる鍵の渡し方（操作ごとの security と x-required-scope は document_security で足す）
SECURITY_SCHEMES = {
    "bearer": {
        "type": "http",
        "scheme": "bearer",
        "description": "ID 提供元が出したアクセストークン（Tauri・CLI・MCP）",
    },
    "session": {
        "type": "apiKey",
        "in": "cookie",
        "name": "evertome_session",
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
    static_dir: Path | None = None,
    *,
    open_book: Callable[[Path], BookServices],
    delivery: Delivery,
    agent_login: AgentLogin,
    backup_repositories: BackupRepositories,
    verifier: TokenVerifier,
    audit: AuditLog,
    browser_login: BrowserLogin | None = None,
    evaluations: Evaluations | None = None,
    usage: DailyUsageQuery | None = None,
    job_queue: JobQueue,
    inline_worker: bool = False,
    lab_file: LabFile = no_lab_file,
) -> FastAPI:
    """画面のサーバー。

    open_book は、本のフォルダから保存の置き場と書き出しを組み立てる関数
    （entrypoints/bootstrap.py の open_book）。見回り（supervisor）は entrypoints/bootstrap.py の
    make_supervisor で組み立てる。delivery は配布の基盤の部品（公開用リポジトリ・成果物の
    置き場・配布の記録。entrypoints/bootstrap.py の make_delivery）。agent_login はエージェントが
    使うアプリ専用の
    ログイン（entrypoints/bootstrap.py の make_login）。backup_repositories は本の控えを送る
    非公開リポジトリを作る口（entrypoints/bootstrap.py の make_backup_repositories。#100）。
    verifier はアクセストークンを確かめる口、audit は書き換える操作の記録
    （#151。bootstrap.py の make_access）。browser_login は外から開いた画面のログイン（BFF。
    #283。提供元の画面のクライアントがなければ None）。evaluations は評価の基盤の部品（採点の
    記録の置き場と LLM の採点役の Claude。bootstrap.py の make_evaluations。#346）。なければ記録の
    置き場だけ books/.evaluations/ に作り、LLM の採点はできない。job_queue は仕事の列（#270。
    bootstrap.py の make_job_queue）。仕事を動かすのは別のプロセスのワーカー
    （`evertome worker`）で、inline_worker なら同じワーカーをこのサーバーの中でも動かす
    （テストと、ワーカーを別に常駐させないとき）。lab_file は掲載コードの実行環境の 1 ファイルを返す
    関数（bootstrap.py の lab_file。ADR 0123）。
    """
    guard = guard or RequestGuard(port=8765)
    queue = job_queue  # ワーカーと同じ置き場を見る
    wake_worker = asyncio.Event()
    evaluations = evaluations or Evaluations(
        store=JsonlRunStore(library.books_dir / ".evaluations"),
        logs_dir=library.books_dir / ".evaluations" / "logs",
        trends=ScoreQueries(library.books_dir / ".evaluations"),
    )
    context = ApiContext(
        library,
        supervisor,
        guard,
        open_book,
        delivery,
        agent_login,
        backup_repositories,
        verifier=verifier,
        audit=audit,
        browser_login=browser_login,
        evaluations=evaluations,
        usage=usage or UsageQueries(library.books_dir),
        jobs=JobBoard(queue, wake=wake_worker.set if inline_worker else lambda: None),
        job_queue=queue,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # 仕事は別のプロセスのワーカーが動かすので、このサーバーを起こし直しても止まらない（#270）
        tasks = [asyncio.create_task(context.watcher.run_forever(poll_seconds))]
        if supervise:
            tasks.append(asyncio.create_task(supervisor.run_forever()))
        if inline_worker:
            deps = job_worker.JobDeps(
                library, open_book, supervisor, delivery, backup_repositories, evaluations
            )
            job_worker.clear_stale_busy_marks(deps)
            worker = job_worker.make_worker(deps, queue)
            await worker.tick()  # 起きたらすぐ印を打ち、待っている仕事を取り出す
            tasks.append(asyncio.create_task(worker.run_forever(poll_seconds, wake_worker)))
        yield
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(
        title="Evertome",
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
            principal = getattr(request.state, "principal", None)
            audit.append(
                {
                    "time": now_iso(),
                    "subject": principal.subject if principal else None,
                    "client_id": principal.client_id if principal else None,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                }
            )
        return response

    for router in (
        session,
        books,
        intake,
        jobs,
        events,
        finish,
        chapters,
        traces,
        status_routes,
        revisions,
        chat,
        ledger,
        links,
        login,
        publish,
        versions,
        evaluation_routes,
        usage_routes,
        experiment_routes,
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
    app.include_router(lab_router(lab_file), dependencies=authorized)
    document_security(app)

    def protected_resource(request: Request) -> JSONResponse:
        """資源のメタデータ（RFC 9728）：どの提供元のトークンを受け付けるか。鍵なしで読める。"""
        base = str(request.base_url).rstrip("/")
        body = {
            "resource": f"{base}{API_PREFIX}",
            "bearer_methods_supported": ["header"],
            **verifier.metadata(),
        }
        return JSONResponse(body)

    app.add_api_route(
        PROTECTED_RESOURCE_PATH, protected_resource, methods=["GET"], include_in_schema=False
    )

    # ---- 画面 -------------------------------------------------------------------

    # 手元でビルドした画面（clients/web/dist）があればそれ、なければ Release から受け取ったもの
    if static_dir is None:
        static_dir = screen_dir()
    index_path = static_dir / "index.html"

    def index() -> HTMLResponse:
        if not index_path.exists():
            # 古いサーバーは、更新で場所が変わった画面を探していることがある
            if context.code_outdated():
                return HTMLResponse(f"{SERVER_OUTDATED}{RESTART_SERVER}")
            return HTMLResponse(
                "画面がまだ入っていません"
                "（uv run evertome web install か、clients/web で npm run build）"
            )
        html = index_path.read_text(encoding="utf-8")
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    app.add_api_route("/", index, methods=["GET"], include_in_schema=False)
    app.add_api_route("/index.html", index, methods=["GET"], include_in_schema=False)
    if (static_dir / "assets").exists():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

    # 同梱の使い方（Markdown と写真）。画面の /guide が読む（#487、ADR 0089）。製品の説明なので
    # ログインなしで出す。StaticFiles は使い方のフォルダの外を出さない
    app.mount("/manual", StaticFiles(directory=MANUAL_DIR), name="manual")

    # 画面の場所はふつうのパス（/books/<本>/runs など。#353、ADR 0048）。API と画面のファイル
    # 以外のパスには画面を返し、画面がパスを読んでページを出す。API のパスはこのルートに
    # かからないので、知らない場所は 404、ほかのメソッドだけある場所は 405 のまま
    def screen_path(path: str) -> Response:
        return index()

    app.add_api_route("/{path:screen_path}", screen_path, methods=["GET"], include_in_schema=False)

    return app
