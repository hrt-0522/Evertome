import json

import pytest
from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    RateLimitEvent,
    ResultMessage,
    SystemMessage,
    TextBlock,
)
from claude_agent_sdk.types import RateLimitInfo

from evertome.generation.adapters.claude import session as session_module


def result_message(**overrides) -> ResultMessage:
    values = dict(
        subtype="success",
        duration_ms=1000,
        duration_api_ms=900,
        is_error=False,
        num_turns=2,
        session_id="session-1",
        total_cost_usd=0.5,
        usage={"input_tokens": 10, "cache_read_input_tokens": 90, "output_tokens": 5},
        result="おわり",
        model_usage={"claude-opus-5-5": {}},
    )
    values.update(overrides)
    return ResultMessage(**values)


def assistant(message_id: str, output_tokens: int) -> AssistantMessage:
    return AssistantMessage(
        content=[TextBlock(text="…")],
        model="claude-opus-5-5",
        message_id=message_id,
        usage={"input_tokens": 1, "output_tokens": output_tokens},
    )


async def run_with(monkeypatch, tmp_path, messages, raise_after=None):
    async def fake_query(prompt, options):
        for message in messages:
            yield message
        if raise_after:
            raise raise_after

    monkeypatch.setattr(session_module, "query", fake_query)
    return await session_module.run_session("やって", ClaudeAgentOptions(), tmp_path / "s.jsonl")


async def test_ok_session_collects_init_turns_and_log(monkeypatch, tmp_path):
    init = SystemMessage("init", {"skills": ["chapter-workflow"], "tools": ["Read"]})
    outcome = await run_with(
        monkeypatch,
        tmp_path,
        [
            init,
            assistant("m1", 3),
            assistant("m1", 7),
            assistant("m2", 4),
            result_message(),
        ],
    )
    assert outcome.status == "ok"
    assert outcome.init["skills"] == ["chapter-workflow"]
    assert [turn.message_id for turn in outcome.turns] == ["m1", "m2"]
    assert outcome.turns[0].usage["output_tokens"] == 7  # 重ねて足さず、最後の値
    lines = (tmp_path / "s.jsonl").read_text().splitlines()
    assert json.loads(lines[-1])["type"] == "ResultMessage"


async def test_rate_limit_event_makes_session_unavailable(monkeypatch, tmp_path):
    event = RateLimitEvent(
        rate_limit_info=RateLimitInfo(
            status="rejected", resets_at=1762500000, rate_limit_type="seven_day"
        ),
        uuid="u",
        session_id="s",
    )
    error_result = result_message(is_error=True, api_error_status=429, num_turns=1)
    outcome = await run_with(
        monkeypatch, tmp_path, [event, error_result], raise_after=RuntimeError("boom")
    )
    assert outcome.status == "unavailable"
    assert (outcome.limit_resets_at, outcome.limit_type) == (1762500000, "seven_day")
    assert outcome.error_message == "RuntimeError: boom"


async def test_no_result_is_error(monkeypatch, tmp_path):
    outcome = await run_with(monkeypatch, tmp_path, [], raise_after=RuntimeError("x"))
    assert outcome.status == "error"


async def test_cli_that_never_starts_is_unavailable(monkeypatch, tmp_path):
    """CLI が立ち上がらない（初期化の待ちが切れる）のは章の誤りではない。待ってやり直す（#327）。"""
    outcome = await run_with(
        monkeypatch, tmp_path, [], raise_after=Exception("Control request timeout: initialize")
    )
    assert outcome.status == "unavailable"
    assert outcome.limit_resets_at is None and outcome.limit_type == "startup"
    assert "initialize" in outcome.error_message


async def test_timeout_after_the_session_started_is_still_an_error(monkeypatch, tmp_path):
    init = SystemMessage("init", {"skills": [], "tools": ["Read"]})
    outcome = await run_with(
        monkeypatch, tmp_path, [init], raise_after=Exception("Control request timeout: initialize")
    )
    assert outcome.status == "error"


async def test_model_from_response_only_when_usage_missing(monkeypatch, tmp_path):
    result = result_message(model_usage=None)
    assert not (await run_with(monkeypatch, tmp_path, [result])).models
    observed = await run_with(monkeypatch, tmp_path, [assistant("m1", 3), result])
    assert observed.models == ["claude-opus-5-5"]


UNREACHABLE = "API Error: Can't reach the API server — check your internet or DNS (ENOTFOUND)"


@pytest.mark.parametrize(
    ("result", "status", "limit_type"),
    [
        (UNREACHABLE, None, "network"),
        ("API Error: Connection error.", None, "network"),
        ("API Error: Request timed out.", None, "network"),
        # 応答が返ったあとのエラーは、待っても直るとは限らないので数える
        ("API Error: 500 Internal server error", 500, None),
        ("API Error: Claude's response exceeded the 32000 output token maximum", None, None),
        ("章に connection の説明を書いた", None, None),
    ],
)
async def test_an_unreachable_server_is_told_from_other_errors(
    monkeypatch, tmp_path, result, status, limit_type
):
    """ネットが切れているときの結果（#771）。subtype は success で、状態の番号もない。"""
    message = result_message(is_error=True, num_turns=1, result=result, api_error_status=status)
    outcome = await run_with(monkeypatch, tmp_path, [message], RuntimeError("exit code: 1"))
    assert (outcome.status, outcome.limit_type) == ("error", limit_type)
