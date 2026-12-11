"""画面のログイン（#151・#283。ADR 0044）。型は schemas/session.py。

この Mac の上の画面は、提供元を通さずに POST /session:local でクッキーを受け取る。

外から開いた画面は、提供元でログインする（認可コード＋PKCE をサーバーが行う BFF）：
1. GET /session:login：途中の状態（state と PKCE の値）を作り、提供元に飛ばす。state はブラウザにも
   短い間だけのクッキー（SameSite=Lax。提供元から戻るときにも送られる）で持たせ、戻りと照らす
2. GET /session:callback：コードをトークンに替え、アクセストークンを確かめ、セッションのクッキー
   （HttpOnly・SameSite=Strict）を返して画面に戻す。トークンはサーバーが持ち、ブラウザには渡さない
3. GET /session:logout：セッションを終え、提供元の側のログインも終える
この 3 つはブラウザが行き来する場所で、JSON の操作ではないので OpenAPI には載せない。
"""

import urllib.parse

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse

from textbook_creator.application.sessions import SESSION_SECONDS, safe_return_path
from textbook_creator.domain.auth import InvalidTokenError, LoginFailedError, local_screen
from textbook_creator.entrypoints.api.deps import Context, current_principal
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.session import SessionInfo
from textbook_creator.entrypoints.api.security import SESSION_COOKIE

router = APIRouter()

# 提供元から戻る場所（infra/auth0/clients.tf の画面のクライアントの callbacks と同じ）
CALLBACK_PATH = "/api/v1/session:callback"
# ログインの途中の state を、提供元から戻るまでブラウザに持たせるクッキー
LOGIN_STATE_COOKIE = "textbook_login_state"
LOGIN_STATE_PATH = "/api/v1"


def is_https(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"


@router.get("/session")
def get_session(request: Request) -> SessionInfo:
    """今の要求がだれか（画面は、これで admin の操作を出すかを決める）。"""
    return SessionInfo.of_principal(current_principal(request))


def set_session_cookie(
    response: Response, request: Request, session_id: str, max_age: int = SESSION_SECONDS
) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        max_age=max_age,
        httponly=True,
        samesite="strict",
        secure=is_https(request),
        path="/",
    )


@router.post("/session:local")
def create_local_session(ctx: Context, request: Request, response: Response) -> SessionInfo:
    """この Mac の上の画面のログイン：提供元を通さずにクッキーを受け取る。外からは 403。"""
    if not ctx.guard.is_local(request):
        raise ApiProblem(
            403, "not_local", "この Mac の上の画面ではありません。ID 提供元でログインしてください"
        )
    principal = local_screen()
    set_session_cookie(response, request, ctx.sessions.create(principal))
    return SessionInfo.of_principal(principal)


@router.delete("/session", status_code=204)
def delete_session(ctx: Context, request: Request) -> Response:
    """画面のログアウト（セッションを消し、クッキーも消す）。"""
    ctx.sessions.end(request.cookies.get(SESSION_COOKIE, ""))
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


def screen_origin(request: Request) -> str:
    """この画面を開いた場所（提供元に登録した戻り先と合わせる。Host は確かめ済み）。"""
    return str(request.base_url).rstrip("/")


def back_to_screen(request: Request, problem: str) -> RedirectResponse:
    """ログインできなかったとき：画面に戻し、理由を出す（SessionGate が login_error を読む）。"""
    query = urllib.parse.urlencode({"login_error": problem})
    response = RedirectResponse(f"{screen_origin(request)}/?{query}", status_code=303)
    response.delete_cookie(LOGIN_STATE_COOKIE, path=LOGIN_STATE_PATH)
    return response


@router.get("/session:login", include_in_schema=False)
def start_login(ctx: Context, request: Request, return_to: str = "/") -> Response:
    """外から開いた画面のログインを始める：提供元のログインに飛ばす。"""
    if ctx.browser_login is None:
        return back_to_screen(request, "ID 提供元が設定されていません（Mac の上で開いてください）")
    redirect_uri = f"{screen_origin(request)}{CALLBACK_PATH}"
    state, pending = ctx.pending_logins.start(redirect_uri, safe_return_path(return_to))
    try:
        url = ctx.browser_login.authorization_url(redirect_uri, state, pending.code_verifier)
    except LoginFailedError as error:
        return back_to_screen(request, str(error))
    response = RedirectResponse(url, status_code=303)
    response.set_cookie(
        LOGIN_STATE_COOKIE,
        state,
        max_age=int(ctx.pending_logins.lifetime),
        httponly=True,
        samesite="lax",  # 提供元から戻る（よそのサイトからの）移動でも送られるように
        secure=is_https(request),
        path=LOGIN_STATE_PATH,
    )
    return response


@router.get("/session:callback", include_in_schema=False)
def finish_login(
    ctx: Context,
    request: Request,
    code: str = "",
    state: str = "",
    error: str = "",
    error_description: str = "",
) -> Response:
    """提供元から戻ったところ：コードをトークンに替え、確かめて、セッションのクッキーを返す。"""
    if ctx.browser_login is None:
        return back_to_screen(request, "ID 提供元が設定されていません")
    # state は、提供元から戻ってきた値・このブラウザのクッキー・サーバーの控えの 3 つが合うこと
    browser_state = request.cookies.get(LOGIN_STATE_COOKIE, "")
    pending = ctx.pending_logins.finish(state) if state else None
    if not state or state != browser_state or pending is None:
        return back_to_screen(request, "ログインの途中の状態が合いません。ログインし直してください")
    if error:
        return back_to_screen(request, error_description or error)
    if not code:
        return back_to_screen(request, "提供元からコードが返りませんでした")
    try:
        tokens = ctx.browser_login.exchange(code, pending.redirect_uri, pending.code_verifier)
        principal = ctx.verifier.verify(tokens.access_token)
    except (LoginFailedError, InvalidTokenError) as failure:
        return back_to_screen(request, f"ログインできませんでした：{failure}")
    session_id = ctx.sessions.create(principal, tokens.expires_in, tokens.refresh_token)
    response = RedirectResponse(f"{screen_origin(request)}{pending.return_to}", status_code=303)
    set_session_cookie(response, request, session_id)
    response.delete_cookie(LOGIN_STATE_COOKIE, path=LOGIN_STATE_PATH)
    return response


@router.get("/session:logout", include_in_schema=False)
def end_login(ctx: Context, request: Request) -> Response:
    """ログアウト：セッションを終え、外から開いた画面なら提供元の側のログインも終える。"""
    session_id = request.cookies.get(SESSION_COOKIE, "")
    principal = ctx.sessions.get(session_id) if session_id else None
    ctx.sessions.end(session_id)
    home = f"{screen_origin(request)}/"
    target = home
    if ctx.browser_login is not None and principal is not None and principal.kind == "token":
        try:
            target = ctx.browser_login.logout_url(home)
        except LoginFailedError:
            target = home
    response = RedirectResponse(target, status_code=303)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
