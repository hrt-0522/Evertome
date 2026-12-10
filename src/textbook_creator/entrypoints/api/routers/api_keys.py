"""入口の鍵の発行・一覧・取り消しと、画面のログイン（#151。型は schemas/api_keys.py）。

画面は鍵を一度入れると（POST /session）、HttpOnly・SameSite=Strict のクッキーを受け取る。
この Mac の上の画面は、鍵を入れずに POST /session:local でクッキーを受け取れる。
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Path, Request, Response

from textbook_creator.application.api_keys import ApiKeyMissingError, IssuedKey
from textbook_creator.domain.api_keys import ApiKey
from textbook_creator.entrypoints.api.deps import Context, current_key
from textbook_creator.entrypoints.api.pagination import DEFAULT_LIMIT, Cursor, Limit, paginate
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.api_keys import (
    ApiKeyCreate,
    ApiKeyInfo,
    ApiKeyPage,
    CreatedApiKey,
    SessionCreate,
    SessionInfo,
)
from textbook_creator.entrypoints.api.security import SESSION_COOKIE

router = APIRouter()

KeyId = Annotated[str, Path(pattern=r"^[0-9a-f]{12}$", description="鍵の ID")]
COOKIE_DAYS = 30


def set_session_cookie(
    response: Response, request: Request, issued_key: ApiKey, value: str
) -> None:
    max_age = COOKIE_DAYS * 24 * 3600
    if issued_key.expires_at:
        remaining = datetime.fromisoformat(issued_key.expires_at) - datetime.now(UTC)
        max_age = max(0, int(remaining.total_seconds()))
    secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie(
        SESSION_COOKIE,
        value,
        max_age=max_age,
        httponly=True,
        samesite="strict",
        secure=secure,
        path="/",
    )


@router.get("/api-keys")
def list_api_keys(ctx: Context, cursor: Cursor = None, limit: Limit = DEFAULT_LIMIT) -> ApiKeyPage:
    """入口の鍵（作った順）。値は返さない。"""
    page, next_cursor = paginate(
        ctx.keys.list(), key=lambda key: f"{key.created_at}\x00{key.id}", cursor=cursor, limit=limit
    )
    return ApiKeyPage(items=[ApiKeyInfo.of_key(key) for key in page], next_cursor=next_cursor)


@router.post("/api-keys", status_code=201)
def create_api_key(ctx: Context, request: ApiKeyCreate) -> CreatedApiKey:
    """鍵を発行する。値はこの答えにしか入らない（サーバーにはハッシュだけを残す）。"""
    issued: IssuedKey = ctx.keys.issue(
        request.name, request.client, tuple(request.scopes), request.expires_in_days
    )
    return CreatedApiKey(key=ApiKeyInfo.of_key(issued.key), value=issued.value)


@router.delete("/api-keys/{key_id}", status_code=204)
def delete_api_key(ctx: Context, key_id: KeyId) -> Response:
    """鍵を取り消す。その鍵で受け取った画面のクッキーも、次の要求から使えなくなる。"""
    try:
        ctx.keys.revoke(key_id)
    except ApiKeyMissingError as error:
        raise ApiProblem(404, "api_key_missing", f"鍵がありません：{key_id}") from error
    return Response(status_code=204)


@router.get("/session")
def get_session(request: Request) -> SessionInfo:
    """今の要求の鍵（画面は、これで admin の操作を出すかを決める）。"""
    return SessionInfo(key=ApiKeyInfo.of_key(current_key(request)))


@router.post("/session")
def create_session(
    ctx: Context, body: SessionCreate, request: Request, response: Response
) -> SessionInfo:
    """画面のログイン：鍵を確かめ、その鍵をクッキーに入れて返す。"""
    key = ctx.keys.authenticate(body.key)
    if key is None:
        raise ApiProblem(401, "invalid_api_key", "鍵が違うか、取り消されたか、期限が切れています")
    set_session_cookie(response, request, key, body.key)
    return SessionInfo(key=ApiKeyInfo.of_key(key))


@router.post("/session:local")
def create_local_session(ctx: Context, request: Request, response: Response) -> SessionInfo:
    """この Mac の上の画面のログイン：鍵を入れずにクッキーを受け取る。外からは 403。"""
    if not ctx.guard.is_local(request):
        raise ApiProblem(
            403, "not_local", "この Mac の上の画面ではありません。入口の鍵を入れてください"
        )
    issued = ctx.keys.local_screen_key()
    set_session_cookie(response, request, issued.key, issued.value)
    return SessionInfo(key=ApiKeyInfo.of_key(issued.key))


@router.delete("/session", status_code=204)
def delete_session() -> Response:
    """画面のログアウト（クッキーを消す。鍵そのものは取り消さない）。"""
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
