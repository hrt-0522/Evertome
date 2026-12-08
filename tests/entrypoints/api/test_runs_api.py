import pytest
from fastapi.testclient import TestClient
from support import FakeAgent

from textbook_creator.entrypoints.api.routers.runs import create_app, watch
from textbook_creator.workflow.model import NodeResult
from textbook_creator.workflow.runtime import Runner, RunnerSettings
from textbook_creator.workflow.runtime.reader import RunReader


@pytest.fixture
async def finished_run(tmp_path, registry):
    agent = FakeAgent(
        {"writer": [NodeResult("done", attributes={"gen_ai.usage.input_tokens": 1})] * 2}
    )
    runner = Runner(
        registry,
        tmp_path,
        RunnerSettings(runs_dir=tmp_path / "runs", trace_context_keys=("chapter_id",)),
        agent_executor=agent,
    )
    report = await runner.start("book")
    return tmp_path / "runs", report.run_id


def test_api_lists_and_reads_runs(finished_run):
    runs_dir, run_id = finished_run
    client = TestClient(create_app(runs_dir))
    runs = client.get("/api/v1/runs").json()
    assert runs[0]["run_id"] == run_id and runs[0]["status"] == "completed"
    detail = client.get(f"/api/v1/runs/{run_id}").json()
    assert detail["graph"]["entry"] == "book"
    assert detail["domain"]["rows"][0][0] == "ch01"
    first = client.get(f"/api/v1/runs/{run_id}/spans").json()
    assert first["spans"] and first["offset"] > 0
    rest = client.get(f"/api/v1/runs/{run_id}/spans", params={"offset": first["offset"]}).json()
    assert rest["spans"] == []
    metrics = client.get(f"/api/v1/runs/{run_id}/metrics").json()
    assert metrics["by_role"]["writer"]["count"] == 2
    assert metrics["by_context"]["chapter_id"]["ch02"]["count"] == 1
    assert metrics["edges"]["book:pick_chapter→chapter_attempt"] == 2


def test_api_refuses_paths_outside_runs(finished_run):
    runs_dir, run_id = finished_run
    client = TestClient(create_app(runs_dir))
    assert client.get("/api/v1/runs/..%2F..%2Fetc").status_code == 404
    assert client.get(f"/api/v1/runs/{run_id}/sessions/..%2Frun.json").status_code == 404


async def test_stream_sends_changes_then_stops_on_disconnect(finished_run):
    runs_dir, run_id = finished_run

    class Request:
        calls = 0

        async def is_disconnected(self):
            self.calls += 1
            return self.calls > 1

    events = [event async for event in watch(RunReader(runs_dir), run_id, Request(), 0, 0)]
    names = [event.split("\n")[0].removeprefix("event: ") for event in events]
    assert names[:2] == ["hello", "run"]
    assert "spans" in names
