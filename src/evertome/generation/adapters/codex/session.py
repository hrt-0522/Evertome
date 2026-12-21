"""専用の ChatGPT ログインを使い、公式 SDK の有効期間を排他する。"""

import asyncio
import fcntl
import os
from collections.abc import AsyncIterator, Coroutine
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from openai_codex import CodexConfig, JsonRpcError, TransportClosedError
from openai_codex import CodexError as SDKError
from openai_codex.async_client import AsyncCodexClient

from evertome.generation.adapters.app_data import default_data_dir
from evertome.workflow.runtime.limits import RateLimited


class CodexError(RuntimeError):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.limit_type = kind


def failure(detail: str) -> CodexError | RateLimited:
    """生のエラー・レスポンスを例外に入れない。"""
    text = detail.lower()
    if any(x in text for x in ("not logged", "not authenticated", "login required")):
        return RateLimited(
            "Codex 専用ログイン後に再開",
            limit_type="login",
            needs_person=True,
            retry_after_seconds=600,
        )
    if any(
        x in text
        for x in (
            "expired",
            "401",
            "unauthorized",
            "invalid_grant",
            "refresh_token",
            "invalid_token",
        )
    ):
        return RateLimited(
            "Codex の認証切れ。再ログイン後に再開",
            limit_type="expired",
            needs_person=True,
            retry_after_seconds=600,
        )
    if any(
        x in text
        for x in (
            "usagelimit",
            "ratelimitexceeded",
            "usage limit",
            "429",
            "rate limit",
            "quota",
            "rate_limit",
            "usage_limit",
        )
    ):
        return RateLimited("Codex 上限。回復まで待機または中断", limit_type="quota")
    if "model" in text:
        return CodexError("model", "Codex の指定モデルが利用可能か確認して再開")
    if any(
        x in text
        for x in ("network", "timeout", "connection", "httpconnection", "streamdisconnected")
    ):
        return CodexError("network", "Codex 専用サーバーと通信を確認して再開")
    return CodexError("execution", "Codex の実行に失敗。実行環境を確認して再開")


@asynccontextmanager
async def exclusive(home: Path) -> AsyncIterator[None]:
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (home / "session.lock").open("a") as lock:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                await asyncio.sleep(0.1)
        yield


def configuration(home: Path) -> CodexConfig:
    # SDK は親環境に上書きする。親の鍵やほかのサービスの設定は子へ渡さない。
    env = {key: "" for key in os.environ if key not in {"PATH", "LANG", "LC_ALL", "TMPDIR"}}
    env.update(HOME=str(home), CODEX_HOME=str(home))
    return CodexConfig(
        cwd=str(home),
        env=env,
        config_overrides=(
            'forced_login_method="chatgpt"',
            'cli_auth_credentials_store="file"',
            'model_provider="openai"',
            'web_search="disabled"',
        ),
    )


async def finish_lifecycle(operation: Coroutine[Any, Any, None]) -> None:
    # SDK の起動・終了は別スレッド。中断時も処理が済むまで排他を解かない。
    task = asyncio.create_task(operation)
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.gather(task, return_exceptions=True)
        raise


@asynccontextmanager
async def connect() -> AsyncIterator[AsyncCodexClient]:
    home = (default_data_dir() / "codex").absolute()
    try:
        async with exclusive(home), asyncio.timeout(1800):
            if (home / "server.sock").exists():
                raise CodexError(
                    "network", "旧 Codex 常駐サーバーを停止し server.sock を確認してください"
                )
            client = AsyncCodexClient(configuration(home))
            try:
                await finish_lifecycle(client.start())
                await client.initialize()
                account = (await client.account_read()).account
                if account is None or account.root.type != "chatgpt":
                    raise failure("not logged in")
                yield client
            finally:
                await finish_lifecycle(client.close())
    except JsonRpcError as exc:
        raise failure(f"{exc.code} {exc.message} {exc.data}") from None
    except (
        TransportClosedError,
        OSError,
        TimeoutError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
    ):
        raise failure("connection") from None
    except SDKError as exc:
        raise failure(str(exc)) from None
