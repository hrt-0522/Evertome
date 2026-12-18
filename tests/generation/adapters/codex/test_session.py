import pytest

from evertome.generation.adapters.codex.session import failure
from evertome.workflow.runtime.limits import RateLimited, WaitPolicy, decide_wait


@pytest.mark.parametrize(
    ("message", "kind"),
    [
        ("unauthorized", "expired"),
        ("not logged in", "login"),
        ("usageLimitExceeded", "quota"),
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


def test_transport(tmp_path):
    from evertome.generation.adapters.codex.session import transport

    assert transport(tmp_path, "stdio") == ["--listen", "stdio://"]
    with pytest.raises(Exception, match="通信"):
        transport(tmp_path, "proxy")
