"""失敗の返し方：すべての失敗を Problem Details（RFC 9457）の形にそろえる。

画面・CLI・MCP は `code` で分岐し、`detail`（日本語の説明）は人に見せる。
`code` を決めずに投げた HTTPException は、状態の番号から決めた `code` を付ける
（型を付ける Issue #144〜#148 で、操作ごとに細かい `code` に置き換えていく）。
docs/design/api.md 2 節。
"""

from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from textbook_creator.application.jobs import JobBusyError
from textbook_creator.common.etags import StaleError

PROBLEM_MEDIA_TYPE = "application/problem+json"

# 状態の番号から決める code（操作ごとの code がないとき）
CODE_BY_STATUS = {
    400: "invalid_request",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    412: "precondition_failed",
    421: "misdirected_request",
    422: "validation_failed",
    500: "internal_error",
    502: "upstream_failed",
}


class InvalidField(BaseModel):
    """送った中身のうち、約束と合わなかったところ（422 の errors）。"""

    loc: list[str | int] = Field(description="合わなかった場所（body・query と、その中の項目名）")
    msg: str
    type: str | None = None


def _type_is_always_sent(schema: dict[str, Any]) -> None:
    """type は既定値（about:blank）でもいつも返すので、約束では必須にする（#366）。
    errors は、なければ省くので任意のまま。"""
    schema["required"] = [*schema.get("required", []), "type"]


class ProblemDetails(BaseModel):
    """失敗の形（RFC 9457 に code と errors を足したもの）。"""

    model_config = ConfigDict(json_schema_extra=_type_is_always_sent)

    type: str = "about:blank"
    title: str
    status: int
    detail: str
    code: str
    errors: list[InvalidField] | None = None


class ApiProblem(HTTPException):
    """code を決めて投げる失敗。"""

    def __init__(
        self, status_code: int, code: str, detail: str, headers: dict[str, str] | None = None
    ) -> None:
        super().__init__(status_code, detail, headers)
        self.code = code


# すべての操作の OpenAPI に載せる失敗の答え（FastAPI が足す 422 の古い形も、これで置き換わる）
PROBLEM_RESPONSES: dict[int | str, dict[str, Any]] = {
    "4XX": {"model": ProblemDetails, "description": "要求の誤り（Problem Details）"},
    "5XX": {"model": ProblemDetails, "description": "サーバーの失敗（Problem Details）"},
}


def problems_as_problem_json(document: dict[str, Any]) -> dict[str, Any]:
    """失敗の答えの中身の種類を application/problem+json にする
    （FastAPI は model を application/json に置くが、実際に返すのは problem+json）。"""
    for item in document.get("paths", {}).values():
        for operation in item.values():
            for status, response in operation.get("responses", {}).items():
                content = response.get("content", {})
                if status in ("4XX", "5XX") and "application/json" in content:
                    response["content"] = {PROBLEM_MEDIA_TYPE: content["application/json"]}
    return document


def title_for(status: int) -> str:
    from http import HTTPStatus

    try:
        return HTTPStatus(status).phrase
    except ValueError:
        return "Error"


def problem_response(
    status: int,
    detail: str,
    code: str | None = None,
    headers: dict[str, str] | None = None,
    errors: list[InvalidField] | None = None,
) -> JSONResponse:
    problem = ProblemDetails(
        title=title_for(status),
        status=status,
        detail=detail,
        code=code or CODE_BY_STATUS.get(status, "error"),
        errors=errors,
    )
    return JSONResponse(
        problem.model_dump(exclude_none=True),
        status_code=status,
        headers=headers,
        media_type=PROBLEM_MEDIA_TYPE,
    )


INVALID_FIELD_REASONS = {
    "string_pattern_mismatch": "書き方が正しくありません",
    "string_too_short": "短すぎます",
    "string_too_long": "長すぎます",
    "missing": "ありません",
    "extra_forbidden": "知らない項目です",
}
WHERE_PARTS = {"body", "query", "path", "header"}


def describe_invalid_field(item: InvalidField) -> str:
    """人に見せる一言にする（例：verify_domains の 1 つ目：書き方が正しくありません）。"""
    names = [part for part in item.loc if part not in WHERE_PARTS]
    place = ""
    for part in names:
        place += f" の {part + 1} つ目" if isinstance(part, int) else ("." if place else "") + part
    reason = INVALID_FIELD_REASONS.get(item.type or "", item.msg.removeprefix("Value error, "))
    return f"{place or '中身'}：{reason}"


def install_problem_handlers(app: FastAPI) -> None:
    build_openapi = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            app.openapi_schema = problems_as_problem_json(build_openapi())
        return app.openapi_schema

    app.openapi = openapi  # type: ignore[method-assign]

    @app.exception_handler(StarletteHTTPException)
    async def http_problem(request: Request, error: StarletteHTTPException) -> JSONResponse:
        detail = error.detail if isinstance(error.detail, str) else title_for(error.status_code)
        return problem_response(
            error.status_code,
            detail,
            getattr(error, "code", None),
            dict(error.headers) if error.headers else None,
        )

    @app.exception_handler(JobBusyError)
    async def job_busy_problem(request: Request, error: JobBusyError) -> JSONResponse:
        return problem_response(
            409,
            f"前の仕事がまだ動いています（{error.job.id}）。終わってから送ってください",
            "job_busy",
        )

    @app.exception_handler(StaleError)
    async def stale_problem(request: Request, error: StaleError) -> JSONResponse:
        return problem_response(412, str(error))

    @app.exception_handler(RequestValidationError)
    async def validation_problem(request: Request, error: RequestValidationError) -> JSONResponse:
        errors = [
            InvalidField(
                loc=list(item.get("loc", ())), msg=item.get("msg", ""), type=item.get("type")
            )
            for item in error.errors()
        ]
        described = "、".join(describe_invalid_field(item) for item in errors[:3])
        return problem_response(
            422, f"送った中身が API の約束と合いません（{described}）", errors=errors
        )
