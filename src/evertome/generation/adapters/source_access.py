"""運用環境の権限を読み直す。接続情報・主体は book.json から受け取らない。"""

import os
import re
from pathlib import Path

from pydantic import TypeAdapter

from evertome.generation.adapters.source_mcp import Server, authorize, read
from evertome.generation.adapters.source_rag import Index
from evertome.generation.adapters.source_web import seed, web
from evertome.generation.domain.sources import Evidence, Policy, Route


def servers() -> dict[str, Server]:
    try:
        return TypeAdapter(dict[str, Server]).validate_json(
            os.environ.get("EVERTOME_MCP_SERVERS", "{}")
        )
    except ValueError:
        raise PermissionError from None


def index() -> Index:
    path = os.getenv("EVERTOME_RAG_DB")
    reader = os.getenv("EVERTOME_RAG_READER")
    if not path or not reader:
        raise PermissionError
    return Index(Path(path).resolve(), reader)


def validate_sources(policy: Policy | None, verify_code: bool = False) -> None:
    if policy is None:
        return
    if verify_code:
        raise ValueError("情報源の限定中は外部通信を伴うコード検証を無効にしてください")
    for route in policy.routes:
        if route.kind != "mcp" and (route.uri or route.tool):
            raise ValueError("URI と検索ツールは MCP 専用です")
        if route.kind == "web":
            seed(route)
            continue
        if route.mode != "exact" or not re.fullmatch(r"[\w.-]{1,100}", route.target):
            raise ValueError("資料群・接続先の ID を確認してください")
        try:
            if route.kind == "rag":
                index().search(route, "")
            else:
                authorize(route, servers())
        except OSError:
            raise ValueError("資料群または接続先の登録と閲覧権限を確認してください") from None


def fetch(route: Route, question: str) -> list[Evidence]:
    if route.kind == "web":
        return web(route, question)
    if route.kind == "rag":
        return index().search(route, question)
    return read(route, question, servers())
