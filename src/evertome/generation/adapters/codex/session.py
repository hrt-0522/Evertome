"""専用 app-server だけが認証を管理する。各ワーカーはローカルの proxy で接続する。"""

import asyncio
import fcntl
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from evertome.common.environment import setting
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
    if any(x in text for x in ("expired", "401", "unauthorized", "invalid_grant")):
        return RateLimited(
            "Codex の認証切れ。再ログイン後に再開",
            limit_type="expired",
            needs_person=True,
            retry_after_seconds=600,
        )
    if any(x in text for x in ("usagelimit", "usage limit", "429", "rate limit", "quota")):
        return RateLimited("Codex 上限。回復まで待機または中断", limit_type="quota")
    if "model" in text:
        return CodexError("model", "Codex の指定モデルが利用可能か確認して再開")
    if any(
        x in text
        for x in ("network", "timeout", "connection", "httpconnection", "streamdisconnected")
    ):
        return CodexError("network", "Codex 専用サーバーと通信を確認して再開")
    return CodexError("execution", "Codex の実行に失敗。実行環境を確認して再開")


class Session:
    def __init__(self, process: asyncio.subprocess.Process):
        self.process = process
        self.sequence = 0

    async def receive(self) -> dict[str, Any]:
        assert self.process.stdout
        line = await self.process.stdout.readline()
        if not line:
            raise failure("connection")
        data = json.loads(line)
        if not isinstance(data, dict):
            raise failure("connection")
        if data.get("error"):
            raise failure(str(data["error"]))
        if "method" in data and "id" in data:
            raise failure("approval request")
        return data

    async def call(self, method: str, **params: Any) -> dict[str, Any]:
        assert self.process.stdin
        self.sequence += 1
        request: dict[str, Any] = {"method": method, "params": params}
        if method != "initialized":
            request["id"] = self.sequence
        self.process.stdin.write(json.dumps(request).encode() + b"\n")
        await self.process.stdin.drain()
        if method == "initialized":
            return {}
        while True:
            data = await self.receive()
            if data.get("id") == self.sequence:
                return data["result"]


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


@asynccontextmanager
async def connect() -> AsyncIterator[Session]:
    home = default_data_dir() / "codex"
    try:
        async with exclusive(home), asyncio.timeout(1800):
            proc = await asyncio.create_subprocess_exec(
                "codex",
                "app-server",
                *transport(home, setting("CODEX_TRANSPORT") or "proxy"),
                cwd=home,
                env={
                    "CODEX_HOME": str(home),
                    "HOME": str(home),
                    "PATH": os.defpath if "PATH" not in os.environ else os.environ["PATH"],
                },
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                limit=16 * 1024 * 1024,
            )
            try:
                session = Session(proc)
                await session.call("initialize", clientInfo={"name": "evertome", "version": "1"})
                await session.call("initialized")
                account = (await session.call("account/read", refreshToken=False)).get("account")
                if not account or account.get("type") != "chatgpt":
                    raise failure("not logged in")
                yield session
            finally:
                if proc.returncode is None:
                    proc.kill()
                await proc.wait()
    except (OSError, TimeoutError, ValueError, KeyError, TypeError, AttributeError):
        raise failure("connection") from None


def transport(home: Path, mode: str) -> list[str]:
    socket = home / "server.sock"
    if mode == "stdio" and not socket.exists():
        return ["--listen", "stdio://"]
    if mode == "proxy" and socket.is_socket():
        return ["proxy", "--sock", str(socket)]
    raise failure("connection")
