"""認証済みのモデル一覧のみを使用する。推論で利用可否を試さない。"""

import asyncio
import re
from datetime import datetime

import httpx

from evertome.generation.adapters.claude.login import AppLogin
from evertome.generation.adapters.codex.session import CodexError, connect
from evertome.generation.domain.models import PRODUCTION_TABLE, Candidate
from evertome.workflow.runtime.limits import RateLimited

# 実験は確定済み要件から開始。採点は #567 の対象。
CLAUDE_ROLES = tuple(
    role
    for role in PRODUCTION_TABLE
    if role not in {"external_grader", "requirements", "chat", "research"}
)


async def claude_models() -> list[Candidate]:
    token = AppLogin().token()
    if not token:
        return []
    rows = []
    async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
        params = {"limit": "100"}
        while True:
            response = await client.get(
                "https://api.anthropic.com/v1/models",
                params=params,
                headers={
                    "authorization": f"Bearer {token}",
                    "anthropic-version": "2023-06-01",
                    "anthropic-beta": "oauth-2025-04-20",
                },
            )
            response.raise_for_status()
            page = response.json()
            for item in page["data"]:
                match = re.search(r"\b(opus|sonnet|haiku|fable)\b", item["display_name"], re.I)
                if match and item["type"] == "model":
                    rows.append(
                        (match[1].lower(), item["id"], datetime.fromisoformat(item["created_at"]))
                    )
            if not page.get("has_more"):
                break
            params["after_id"] = page["last_id"]
    return [
        Candidate(
            "claude",
            family,
            mid,
            latest=created == max(d for f, _, d in rows if f == family),
            roles=CLAUDE_ROLES,
        )
        for family, mid, created in rows
    ]


async def codex_models() -> list[Candidate]:
    result = []
    async with connect() as server:
        cursor = None
        while True:
            page = await server.call("model/list", cursor=cursor, includeHidden=False)
            for item in page["data"]:
                if item.get("hidden") or "text" not in item.get("inputModalities", ["text"]):
                    continue
                result.append(
                    Candidate(
                        "codex",
                        item["displayName"],
                        item["model"],
                        efforts=tuple(
                            e["reasoningEffort"] for e in item["supportedReasoningEfforts"]
                        ),
                        roles=("writer", "content_reviewer"),
                    )
                )
            cursor = page.get("nextCursor")
            if not cursor:
                return result


async def discover() -> tuple[tuple[Candidate, ...], dict[str, str]]:
    result = []
    errors = {}
    for provider, fetch in (("claude", claude_models), ("codex", codex_models)):
        try:
            async with asyncio.timeout(10):
                candidates = await fetch()
            if not candidates:
                errors[provider] = "候補なし。専用ログインと利用権を確認してください"
            result.extend(candidates)
        except (RateLimited, CodexError) as exc:
            errors[provider] = str(exc)
        except (httpx.HTTPError, OSError, ValueError, TypeError, KeyError, AttributeError):
            errors[provider] = "候補取得失敗。接続と認証を確認してください"
    return tuple(result), errors
