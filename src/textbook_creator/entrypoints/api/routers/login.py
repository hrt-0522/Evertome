"""アプリのログイン：エージェントが使う長期トークン（ターミナルの claude とは分ける）。

型は schemas/agent_login.py（#148）。トークンの値は返さない。状態（未設定・使える・もうすぐ切れる・
切れている）だけを返す。入口の鍵（#151）と分けるため、資源の名前は agent-login にする。

トークンは丸ごと置き換える秘密の値で、読んだ値をもとに直すものではないので、If-Match は求めない。
"""

from datetime import UTC, datetime

from fastapi import APIRouter

from textbook_creator.domain.agent_login import LoginStatus, LoginTokenError
from textbook_creator.entrypoints.api.deps import Context, protected
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.agent_login import AgentLoginStatus, AgentLoginToken

router = APIRouter()


def status_of(status: LoginStatus) -> AgentLoginStatus:
    return AgentLoginStatus.of(status.to_json(datetime.now(UTC)))


@router.get("/agent-login")
def get_agent_login(ctx: Context) -> AgentLoginStatus:
    return status_of(ctx.login.status())


@router.put("/agent-login", dependencies=protected)
def save_agent_login(ctx: Context, request: AgentLoginToken) -> AgentLoginStatus:
    """トークンを確かめて保存する。空白が入っている・API キーなら 400。"""
    try:
        return status_of(ctx.login.save_token(request.token))
    except LoginTokenError as error:
        raise ApiProblem(400, "invalid_login_token", str(error)) from error


@router.delete("/agent-login", dependencies=protected)
def clear_agent_login(ctx: Context) -> AgentLoginStatus:
    return status_of(ctx.login.clear())


@router.post("/agent-login:verify", dependencies=protected)
async def verify_agent_login(ctx: Context) -> AgentLoginStatus:
    """保存したトークンで、軽いモデルにごく短い問い合わせを 1 回して確かめる。

    利用枠を少し使う。トークンがまだなければ 409。
    """
    if not ctx.login.status().configured:
        raise ApiProblem(409, "login_token_missing", "先にトークンを入れてください")
    return status_of(await ctx.login.verify())
