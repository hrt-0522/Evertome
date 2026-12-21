"""認証済みのモデル一覧のみを使用する。推論で利用可否を試さない。"""

import asyncio
import os
import re

from anthropic import (
    AnthropicError,
    AsyncAnthropic,
    AuthenticationError,
    DefaultAsyncHttpxClient,
    RateLimitError,
)
from openai_codex.types import ModelListResponse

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
    # SDK は環境のカスタムヘッダーも取り込む。別の認証情報を混ぜない。
    if os.environ.get("ANTHROPIC_CUSTOM_HEADERS"):
        raise ValueError("ANTHROPIC_CUSTOM_HEADERS")
    rows = []
    async with AsyncAnthropic(
        auth_token=token,
        base_url="https://api.anthropic.com",
        default_headers={"anthropic-beta": "oauth-2025-04-20"},
        http_client=DefaultAsyncHttpxClient(trust_env=False, follow_redirects=False),
        timeout=5,
        max_retries=0,
    ) as client:
        async for item in client.models.list(limit=100):
            match = re.search(r"\b(opus|sonnet|haiku|fable)\b", item.display_name, re.I)
            if match and item.type == "model" and item.lifecycle != "retired":
                rows.append((match[1].lower(), item.id, item.created_at))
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
        page = await server.model_list(include_hidden=False)
        while True:
            for item in page.data:
                if item.hidden or not any(
                    getattr(mode, "value", mode) == "text" for mode in item.input_modalities or ()
                ):
                    continue
                result.append(
                    Candidate(
                        "codex",
                        item.display_name,
                        item.model,
                        efforts=tuple(
                            e.reasoning_effort.value for e in item.supported_reasoning_efforts
                        ),
                        roles=("writer", "content_reviewer"),
                    )
                )
            if not page.next_cursor:
                return result
            # model_list の引数は include_hidden だけ。続きも SDK の型付き API で取得する。
            page = await server.request(
                "model/list",
                {"cursor": page.next_cursor, "includeHidden": False},
                response_model=ModelListResponse,
            )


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
        except AuthenticationError:
            errors[provider] = "Claude の専用ログインを確認してください"
        except RateLimitError:
            errors[provider] = "Claude の利用上限。回復後に再試行してください"
        except (AnthropicError, OSError, ValueError, TypeError, KeyError, AttributeError):
            errors[provider] = "候補取得失敗。接続と認証を確認してください"
    return tuple(result), errors
