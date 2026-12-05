"""アプリのログイン：エージェントが使う長期トークン（ターミナルの claude とは分ける）。

トークンの値は画面に返さない。状態（未設定・使える・もうすぐ切れる・切れている）だけを返す。
"""

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from textbook_creator.domain.agent_login import LoginTokenError
from textbook_creator.entrypoints.api.deps import Context, protected

router = APIRouter()


def status_json(ctx: Context) -> dict[str, Any]:
    return ctx.login.status().to_json(datetime.now(UTC))


@router.get("/api/login")
def login_status(ctx: Context) -> dict[str, Any]:
    return status_json(ctx)


@router.post("/api/login", dependencies=protected)
def save_login_token(ctx: Context, token: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
    try:
        status = ctx.login.save_token(token)
    except LoginTokenError as error:
        raise HTTPException(400, str(error)) from error
    return status.to_json(datetime.now(UTC))


@router.delete("/api/login", dependencies=protected)
def clear_login_token(ctx: Context) -> dict[str, Any]:
    return ctx.login.clear().to_json(datetime.now(UTC))


@router.post("/api/login/verify", dependencies=protected)
async def verify_login(ctx: Context) -> dict[str, Any]:
    """保存したトークンで、軽いモデルにごく短い問い合わせを 1 回して確かめる。

    利用枠を少し使う。
    """
    if not ctx.login.status().configured:
        raise HTTPException(400, "先にトークンを入れてください")
    status = await ctx.login.verify()
    return status.to_json(datetime.now(UTC))
