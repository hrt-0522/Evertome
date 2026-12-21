import pytest

from evertome.generation.adapters.codex.session import failure
from evertome.workflow.runtime.limits import RateLimited, WaitPolicy, decide_wait


@pytest.mark.parametrize(
    ("message", "kind"),
    [
        ("unauthorized", "expired"),
        ("not logged in", "login"),
        ("usageLimitExceeded", "quota"),
        ("rateLimitExceeded", "quota"),
        ("unsupported model", "model"),
        ("timeout", "network"),
        ("turn failed", "execution"),
    ],
)
def test_failure_is_safe(message, kind):
    error = failure(message + " private-token")
    assert "private-token" not in str(error)
    assert error.limit_type == kind
    if kind == "quota":
        assert isinstance(error, RateLimited)
        assert decide_wait(WaitPolicy(), error, 1).action == "wait"
        assert decide_wait(WaitPolicy(max_wait_seconds=1), error, 1).action == "pause"


def test_workers_serialize(tmp_path):
    import asyncio

    from evertome.generation.adapters.codex.session import exclusive

    visits = []

    async def job(i):
        async with exclusive(tmp_path):
            visits.append(i)
            await asyncio.sleep(0.01)
            visits.append(i)

    async def run():
        await asyncio.gather(job(1), job(2))

    asyncio.run(run())
    assert visits == [1, 1, 2, 2]


@pytest.mark.asyncio
async def test_legacy_socket_blocks_sdk(tmp_path, monkeypatch):
    from evertome.generation.adapters.codex import session

    monkeypatch.setattr(session, "default_data_dir", lambda: tmp_path)
    (tmp_path / "codex").mkdir()
    (tmp_path / "codex/server.sock").touch()
    with pytest.raises(session.CodexError, match="server.sock"):
        async with session.connect():
            pytest.fail("旧サーバーが残っている")


@pytest.mark.asyncio
@pytest.mark.parametrize("account", [None, {"type": "apiKey"}])
async def test_sdk_rejects_non_chatgpt_and_closes(tmp_path, monkeypatch, account):
    import os
    from unittest.mock import patch

    from openai_codex.types import GetAccountResponse

    from evertome.generation.adapters.codex import session

    monkeypatch.setattr(session, "default_data_dir", lambda: tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", "personal")
    monkeypatch.setenv("CODEX_HOME", "personal")
    with patch.object(session, "AsyncCodexClient", autospec=True) as factory:
        client = factory.return_value
        client.account_read.return_value = GetAccountResponse.model_validate(
            {"account": account, "requiresOpenaiAuth": True}
        )
        with pytest.raises(RateLimited, match="専用ログイン"):
            async with session.connect():
                pytest.fail("専用ログインがない")
        config = factory.call_args.args[0]
        assert config.env["HOME"] == config.env["CODEX_HOME"] == str(tmp_path / "codex")
        assert config.env["OPENAI_API_KEY"] == ""
        assert os.environ["CODEX_HOME"] == os.environ["OPENAI_API_KEY"] == "personal"
        client.initialize.assert_awaited_once()
        client.close.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(("code", "kind"), [(401, "expired"), (429, "quota")])
async def test_sdk_errors_are_safe_and_release_session(tmp_path, monkeypatch, code, kind):
    from unittest.mock import patch

    from openai_codex import CodexRpcError
    from openai_codex.types import GetAccountResponse

    from evertome.generation.adapters.codex import session

    monkeypatch.setattr(session, "default_data_dir", lambda: tmp_path)
    with patch.object(session, "AsyncCodexClient", autospec=True) as factory:
        client = factory.return_value
        client.account_read.return_value = GetAccountResponse.model_validate(
            dict(account=dict(type="chatgpt", email=None, planType="pro"), requiresOpenaiAuth=True)
        )
        client.model_list.side_effect = CodexRpcError(code, "private")
        with pytest.raises(RateLimited) as caught:
            async with session.connect() as sdk:
                await sdk.model_list()
        assert caught.value.limit_type == kind
        assert "private" not in str(caught.value)
        client.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_cancel_during_sdk_start_closes_before_unlock(tmp_path, monkeypatch):
    import asyncio
    from unittest.mock import patch

    from evertome.generation.adapters.codex import session

    monkeypatch.setattr(session, "default_data_dir", lambda: tmp_path)
    entered = asyncio.Event()
    order = []

    async def start():
        entered.set()
        await asyncio.sleep(0)
        order.append("started")

    async def run():
        async with session.connect():
            pytest.fail("起動中に中断済み")

    with patch.object(session, "AsyncCodexClient", autospec=True) as factory:
        client = factory.return_value
        client.start.side_effect = start
        client.close.side_effect = lambda: order.append("closed")
        task = asyncio.create_task(run())
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert order == ["started", "closed"]
        client.account_read.assert_not_called()
