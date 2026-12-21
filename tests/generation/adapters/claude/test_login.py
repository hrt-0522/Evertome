"""アプリ専用のログイン：ターミナルの claude と分け、長期トークンだけを渡す。"""

import stat

from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ResultMessage, TextBlock

from evertome.generation.adapters.claude import session as session_module
from evertome.generation.adapters.claude.dialog import ClaudeDialog
from evertome.generation.adapters.claude.login import LOGIN_NOTICE, AppLogin
from evertome.generation.adapters.claude.session import SessionOutcome
from evertome.generation.domain.ports import AgentLogin, DialogRequest

TOKEN = "sk-ant-oat01-test"


def failed_result(text: str) -> ResultMessage:
    return ResultMessage(
        subtype="success",
        duration_ms=80,
        duration_api_ms=0,
        is_error=True,
        num_turns=1,
        session_id="s",
        result=text,
    )


def ok_result() -> ResultMessage:
    return ResultMessage(
        subtype="success",
        duration_ms=80,
        duration_api_ms=70,
        is_error=False,
        num_turns=1,
        session_id="s",
        result="OK",
    )


async def run_with(monkeypatch, tmp_path, login, messages, options=None):
    seen = {}

    async def fake_query(prompt, options):
        seen["env"] = dict(options.env)
        for message in messages:
            yield message

    monkeypatch.setattr(session_module, "query", fake_query)
    outcome = await session_module.run_session(
        "やって", options or ClaudeAgentOptions(), tmp_path / "s.jsonl", login=login
    )
    return outcome, seen["env"]


def test_app_login_keeps_the_protocol():
    assert isinstance(AppLogin(), AgentLogin)


def test_saved_token_is_private_and_never_in_the_status(tmp_path):
    login = AppLogin(tmp_path / "app")
    status = login.save_token(f"  {TOKEN}\n")
    assert status.configured and status.saved_at is not None
    assert TOKEN not in str(status.to_json(status.saved_at))
    assert stat.S_IMODE(login.login_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(login.data_dir.stat().st_mode) == 0o700
    assert login.clear().configured is False


async def test_agents_run_with_the_app_config_dir_and_token(monkeypatch, tmp_path):
    login = AppLogin(tmp_path / "app")
    login.save_token(TOKEN)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-api03-leftover")
    options = ClaudeAgentOptions(env={"VERIFY": "1"})
    outcome, env = await run_with(monkeypatch, tmp_path, login, [ok_result()], options)
    assert outcome.status == "ok"
    assert env["CLAUDE_CONFIG_DIR"] == str(tmp_path / "app" / "claude")
    assert env["CLAUDE_CODE_OAUTH_TOKEN"] == TOKEN
    assert env["ANTHROPIC_API_KEY"] == "" and env["ANTHROPIC_AUTH_TOKEN"] == ""
    assert env["VERIFY"] == "1"  # 役が決めた環境変数は残る
    assert options.env == {"VERIFY": "1"}  # 渡された設定は書き換えない


async def test_without_a_token_the_terminal_login_is_still_not_used(monkeypatch, tmp_path):
    login = AppLogin(tmp_path / "app")
    _, env = await run_with(monkeypatch, tmp_path, login, [ok_result()])
    assert env["CLAUDE_CONFIG_DIR"] == str(tmp_path / "app" / "claude")
    assert env["CLAUDE_CODE_OAUTH_TOKEN"] == ""  # SDK が継承する親の値も消す


async def test_authentication_error_is_unauthenticated_and_recorded(monkeypatch, tmp_path):
    login = AppLogin(tmp_path / "app")
    login.save_token(TOKEN)
    text = "Failed to authenticate: this login reached its time limit"
    messages = [
        AssistantMessage(
            content=[TextBlock(text=text)], model="<synthetic>", error="authentication_failed"
        ),
        failed_result(text),
    ]
    outcome, _ = await run_with(monkeypatch, tmp_path, login, messages)
    assert outcome.status == "unauthenticated"
    assert outcome.error_message.startswith(LOGIN_NOTICE) and text in outcome.error_message
    status = login.status()
    assert status.failed_at is not None and status.state(status.failed_at) == "failed"

    # 入れ直して動けたら、失敗の印は消える
    await run_with(monkeypatch, tmp_path, login, [ok_result()])
    assert login.status().failed_at is None


async def test_result_text_alone_is_enough_to_see_a_login_failure(monkeypatch, tmp_path):
    login = AppLogin(tmp_path / "app")
    outcome, _ = await run_with(
        monkeypatch, tmp_path, login, [failed_result("Not logged in · Please run /login")]
    )
    assert outcome.status == "unauthenticated"


async def test_verify_records_the_result(monkeypatch, tmp_path):
    login = AppLogin(tmp_path / "app")
    login.save_token(TOKEN)

    async def fake_query(prompt, options):
        assert options.model == "haiku" and options.max_turns == 1
        yield ok_result()

    monkeypatch.setattr(session_module, "query", fake_query)
    status = await login.verify()
    assert status.check_ok is True and status.checked_at is not None


async def test_dialog_shows_the_login_notice(tmp_path):
    async def fake_session(prompt, options, log_path):
        return SessionOutcome(
            status="unauthenticated",
            log_path=log_path,
            started_at="",
            ended_at="",
            error_message=LOGIN_NOTICE,
        )

    request = DialogRequest(
        system_prompt="",
        allowed_tools=[],
        model="opus",
        max_turns=1,
        cwd=tmp_path,
        output_schema={},
    )
    reply = await ClaudeDialog(fake_session)("やって", request, tmp_path / "d.jsonl")
    assert reply.status == "error" and reply.error_message == LOGIN_NOTICE


async def test_parent_and_role_cannot_replace_dedicated_login(monkeypatch, tmp_path):
    login = AppLogin(tmp_path / "app")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "personal")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://invalid.example")
    options = ClaudeAgentOptions(env={"ANTHROPIC_API_KEY": "role", "VERIFY": "1"})
    _, env = await run_with(monkeypatch, tmp_path, login, [ok_result()], options)
    assert env["CLAUDE_CODE_OAUTH_TOKEN"] == env["ANTHROPIC_API_KEY"] == ""
    assert env["ANTHROPIC_BASE_URL"] == "https://api.anthropic.com"
    assert env["VERIFY"] == "1"
