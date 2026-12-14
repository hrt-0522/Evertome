"""実行を読む API（読むだけ）。

画面の配信は entrypoints/api/app.py、本の登録・Start・Stop・要件定義はほかのルーターが持つ。
ここは runs/ のファイルを読む口だけを作る
（create_app は、実行のフォルダ 1 つだけを見る小さなサーバー）。
実行の状態はエンジンの読み手、スパン・集計・生ログは観測の基盤から読む（#503）。
"""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Query

from evertome.entrypoints.api.pagination import (
    DEFAULT_LIMIT,
    Cursor,
    Limit,
    decode_cursor,
    encode_cursor,
    paginate,
)
from evertome.entrypoints.api.problems import ApiProblem, install_problem_handlers
from evertome.entrypoints.api.schemas.runs import (
    RunDetail,
    RunMetrics,
    RunPage,
    SessionLog,
    SpanPage,
)
from evertome.entrypoints.observing import shared_run_telemetry
from evertome.observability.domain.ports import InvalidOffsetError, UnknownRecordError
from evertome.workflow.runtime.reader import RunReader, UnknownRunError

# スパンは 1 つの実行で数千になる。画面は最初に全部を読むので、1 ページを大きめにする
SPAN_LIMIT_DEFAULT = 1000
SPAN_LIMIT_MAX = 5000
SpanLimit = Annotated[int, Query(ge=1, le=SPAN_LIMIT_MAX, description="1 ページのスパンの数")]
SpanCursor = Annotated[
    str | None,
    Query(
        description="前のページの next_cursor。なければ最初から",
        pattern=r"^([0-9a-f]{2})*$",
        max_length=64,
    ),
]


def span_offset(cursor: str | None) -> int:
    """スパンの cursor（読んだ位置のバイト数を 16 進にしたもの）を位置に戻す。"""
    if not cursor:
        return 0
    text = decode_cursor(cursor)
    if not text.isascii() or not text.isdigit():
        raise ApiProblem(400, "invalid_cursor", "cursor が読めません。前の答えの値を渡してください")
    return int(text)


def run_router(get_reader: Callable[..., Any]) -> APIRouter:
    """実行を読む API。get_reader は RunReader を返す FastAPI の依存関係
    （ひとつの本なら固定、操作のサーバーなら本の ID から選ぶ）。型は schemas/runs.py（#146）。"""
    router = APIRouter()

    def guard(reader: RunReader, run_id: str) -> None:
        try:
            reader.run_dir(run_id)
        except UnknownRunError as error:
            raise ApiProblem(404, "run_missing", f"実行がありません：{run_id}") from error

    def span_page(reader: RunReader, run_id: str, offset: int, limit: int | None) -> SpanPage:
        try:
            spans, next_offset, has_more = shared_run_telemetry(reader.runs_dir).span_page(
                run_id, offset, limit
            )
        except InvalidOffsetError as error:
            raise ApiProblem(
                400, "invalid_cursor", "cursor の位置が読めません。前の答えの値を渡してください"
            ) from error
        return SpanPage.of(
            {"items": spans, "next_cursor": encode_cursor(str(next_offset)), "has_more": has_more}
        )

    @router.get("/runs")
    def list_runs(
        reader: Annotated[RunReader, Depends(get_reader)],
        cursor: Cursor = None,
        limit: Limit = DEFAULT_LIMIT,
    ) -> RunPage:
        """実行の一覧（新しく始めた順）。"""
        runs = reader.list_runs()
        totals = shared_run_telemetry(reader.runs_dir).totals_by_run(
            [run["run_id"] for run in runs]
        )
        page, next_cursor = paginate(
            [{**run, "totals": totals[run["run_id"]]} for run in runs],
            key=lambda run: f"{run['started_at']}\x00{run['run_id']}",
            cursor=cursor,
            limit=limit,
            descending=True,
        )
        return RunPage.of({"items": page, "next_cursor": next_cursor})

    @router.get("/runs/{run_id}")
    def run_detail(reader: Annotated[RunReader, Depends(get_reader)], run_id: str) -> RunDetail:
        """実行の概要：記録・グラフと役・今の位置・開いているスパン・フェーズの表。"""
        guard(reader, run_id)
        return RunDetail.of(reader.detail(run_id))

    @router.get("/runs/{run_id}/spans")
    def run_spans(
        reader: Annotated[RunReader, Depends(get_reader)],
        run_id: str,
        cursor: SpanCursor = None,
        limit: SpanLimit = SPAN_LIMIT_DEFAULT,
    ) -> SpanPage:
        """スパン（記録した順）。続きは next_cursor から読む。

        増えたことは /events の run.spans_appended で届く。"""
        guard(reader, run_id)
        return span_page(reader, run_id, span_offset(cursor), limit)

    @router.get("/runs/{run_id}/metrics")
    def run_metrics(reader: Annotated[RunReader, Depends(get_reader)], run_id: str) -> RunMetrics:
        """スパンから集計した数（時間・トークン・額・合格までの周の数など）。"""
        guard(reader, run_id)
        detail = reader.detail(run_id)
        metrics = shared_run_telemetry(reader.runs_dir).metrics(run_id)
        metrics["edges"] = (detail.get("checkpoint") or {}).get("edge_counts", {})
        return RunMetrics.of(metrics)

    @router.get("/runs/{run_id}/sessions/{log_name}")
    def session_log(
        reader: Annotated[RunReader, Depends(get_reader)],
        run_id: str,
        log_name: str,
        tail: Annotated[int, Query(ge=1, le=5000, description="終わりから何行")] = 300,
    ) -> SessionLog:
        """エージェントのセッションの生ログ（スパンの graphloop.session_log が指すファイル）。"""
        guard(reader, run_id)
        try:
            entries = shared_run_telemetry(reader.runs_dir).session_log(run_id, log_name, tail)
        except UnknownRecordError as error:
            raise ApiProblem(404, "log_missing", f"ログがありません：{log_name}") from error
        return SessionLog.of({"entries": entries})

    return router


def create_app(runs_dir: Path) -> FastAPI:
    """ひとつの runs/ だけを読む API（テストと、領域を登録せずに見るとき）。"""
    reader = RunReader(runs_dir)
    app = FastAPI(title="graphloop dashboard", docs_url="/api/v1/docs", redoc_url=None)
    install_problem_handlers(app)

    @app.get("/api/v1/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "runs_dir": str(reader.runs_dir)}

    app.include_router(run_router(lambda: reader), prefix="/api/v1")
    return app
