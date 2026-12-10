"""画面のログイン（#151。ADR 0044）。型は schemas/session.py。

この Mac の上の画面は、提供元を通さずに POST /session:local でクッキーを受け取る。外から開いた画面の
ログイン（提供元に飛んで戻る BFF）は #283 で足す。
"""

from fastapi import APIRouter, Request, Response

from textbook_creator.application.sessions import SESSION_SECONDS
from textbook_creator.domain.auth import local_screen
from textbook_creator.entrypoints.api.deps import Context, current_principal
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.session import SessionInfo
from textbook_creator.entrypoints.api.security import SESSION_COOKIE

router = APIRouter()


def is_https(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"


@router.get("/session")
def get_session(request: Request) -> SessionInfo:
    """今の要求がだれか（画面は、これで admin の操作を出すかを決める）。"""
    return SessionInfo.of_principal(current_principal(request))


@router.post("/session:local")
def create_local_session(ctx: Context, request: Request, response: Response) -> SessionInfo:
    """この Mac の上の画面のログイン：提供元を通さずにクッキーを受け取る。外からは 403。"""
    if not ctx.guard.is_local(request):
        raise ApiProblem(
            403, "not_local", "この Mac の上の画面ではありません。ID 提供元でログインしてください"
        )
    principal = local_screen()
    response.set_cookie(
        SESSION_COOKIE,
        ctx.sessions.create(principal),
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="strict",
        secure=is_https(request),
        path="/",
    )
    return SessionInfo.of_principal(principal)


@router.delete("/session", status_code=204)
def delete_session(ctx: Context, request: Request) -> Response:
    """画面のログアウト（セッションを消し、クッキーも消す）。"""
    ctx.sessions.end(request.cookies.get(SESSION_COOKIE, ""))
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
