"""Streamable HTTP の JSON 応答を使う読み取り専用クライアント。"""

import hashlib
import json
import os
import re
from collections.abc import Callable
from http.client import HTTPException, HTTPSConnection
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict

from evertome.generation.domain.sources import Evidence, Route


class Server(BaseModel):
    model_config = ConfigDict(extra="forbid")
    endpoint: str
    uris: list[str]
    tools: list[Literal["search", "search_documents"]] = []
    token_env: str = ""


def authorize(route: Route, servers: dict[str, Server]) -> Server:
    server = servers.get(route.target)
    if (
        not server
        or route.uri not in server.uris
        or not re.fullmatch(r"[a-z][a-z0-9+.-]*://[\w.-]+(?:/[\w-][\w.-]*)+", route.uri)
        or (route.tool and route.tool not in server.tools)
    ):
        raise PermissionError
    url = urlsplit(server.endpoint)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.fragment
        or url.query
        or (server.token_env and not os.getenv(server.token_env))
    ):
        raise PermissionError
    return server


class Rpc:
    protocol = "2025-06-18"

    def __init__(self, server: Server):
        self.url = urlsplit(server.endpoint)
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if server.token_env:
            self.headers["Authorization"] = "Bearer " + os.environ[server.token_env]
        self.number = 0
        info = self(
            "initialize",
            {
                "protocolVersion": self.protocol,
                "capabilities": {},
                "clientInfo": {"name": "evertome", "version": "1"},
            },
        )
        if info.get("protocolVersion") != self.protocol:
            raise OSError
        self.headers["MCP-Protocol-Version"] = self.protocol
        self("notifications/initialized", {})

    def __call__(self, method: str, params: dict) -> dict:
        self.number += 1
        notify = method == "notifications/initialized"
        payload = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            payload["id"] = self.number
        conn = HTTPSConnection(self.url.netloc, timeout=8)
        try:
            conn.request("POST", self.url.path or "/", json.dumps(payload), self.headers)
            response = conn.getresponse()
            if response.status in (401, 403):
                raise PermissionError
            if notify and response.status == 202:
                return {}
            if response.status != 200:
                raise OSError
            if method == "initialize" and (session := response.getheader("Mcp-Session-Id")):
                self.headers["Mcp-Session-Id"] = session
            data = json.loads(response.read(1048576))
            if (
                not isinstance(data, dict)
                or data.get("id") != self.number
                or data.get("jsonrpc") != "2.0"
            ):
                raise OSError
            if data.get("error"):
                if data["error"].get("code") in (401, 403, -32001):
                    raise PermissionError
                raise OSError
            result = data.get("result")
            if not isinstance(result, dict) or result.get("isError"):
                raise OSError
            return result
        except (HTTPException, AttributeError) as exc:
            raise OSError from exc
        finally:
            conn.close()


def read(
    route: Route,
    question: str,
    servers: dict[str, Server],
    rpc: Callable[[str, dict], dict[str, Any]] | None = None,
) -> list[Evidence]:
    server = authorize(route, servers)
    call = rpc or Rpc(server)
    if route.tool:
        result = call(
            "tools/call", {"name": route.tool, "arguments": {"query": question, "uri": route.uri}}
        )
        structured = result.get("structuredContent")
        if not isinstance(structured, dict) or not isinstance(structured.get("uris"), list):
            raise OSError
        if route.uri not in structured["uris"]:
            return []
    contents = call("resources/read", {"uri": route.uri}).get("contents")
    if not isinstance(contents, list):
        raise OSError
    hits = []
    for item in contents:
        if not isinstance(item, dict) or item.get("uri") != route.uri:
            continue
        text = item.get("text")
        if not isinstance(text, str):
            raise OSError
        version = hashlib.sha256(text.encode()).hexdigest()
        for n, line in enumerate(text.splitlines(), 1):
            if any(word.casefold() in line.casefold() for word in question.split()):
                hits.append(Evidence(route, route.uri, version, str(n), line[:800]))
    return hits[:4]
