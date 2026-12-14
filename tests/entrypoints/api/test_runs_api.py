import json

import pytest
from fastapi.testclient import TestClient
from support import FakeAgent

from evertome.entrypoints.api.routers.runs import create_app
from evertome.workflow.model import NodeResult
from evertome.workflow.runtime import Runner, RunnerSettings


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
    assert runs["next_cursor"] is None
    assert runs["items"][0]["run_id"] == run_id and runs["items"][0]["status"] == "completed"
    assert runs["items"][0]["totals"]["input_tokens"] == 2
    detail = client.get(f"/api/v1/runs/{run_id}").json()
    assert "book" in detail["graph"]["graphs"]
    assert detail["domain"]["rows"][0][0] == "ch01"
    first = client.get(f"/api/v1/runs/{run_id}/spans").json()
    assert first["items"] and not first["has_more"]
    rest = client.get(
        f"/api/v1/runs/{run_id}/spans", params={"cursor": first["next_cursor"]}
    ).json()
    assert rest == {"items": [], "next_cursor": first["next_cursor"], "has_more": False}
    metrics = client.get(f"/api/v1/runs/{run_id}/metrics").json()
    assert metrics["by_role"]["writer"]["count"] == 2
    assert metrics["by_role"]["writer"]["input_tokens"] == 2
    assert metrics["by_context"]["chapter_id"]["ch02"]["count"] == 1
    assert metrics["edges"]["book:pick_chapter→chapter_attempt"] == 2


def test_run_detail_reads_records_of_older_versions(finished_run):
    """前のバージョンのエンジンが書いた graph.json（sandbox に extra_domains がない）も読める。"""
    runs_dir, run_id = finished_run
    graph_path = runs_dir / run_id / "graph.json"
    graph = json.loads(graph_path.read_text(encoding="utf-8"))
    role = next(iter(graph["roles"].values()))
    role["sandbox"] = {"enabled": True, "allowed_domains": ["pypi.org"]}
    graph_path.write_text(json.dumps(graph), encoding="utf-8")
    answer = TestClient(create_app(runs_dir)).get(f"/api/v1/runs/{run_id}")
    assert answer.status_code == 200
    assert next(iter(answer.json()["graph"]["roles"].values()))["sandbox"]["extra_domains"] is None


def test_spans_are_read_page_by_page(finished_run):
    runs_dir, run_id = finished_run
    client = TestClient(create_app(runs_dir))
    everything = client.get(f"/api/v1/runs/{run_id}/spans").json()["items"]
    collected, cursor = [], None
    while True:
        params = {"limit": 2} | ({"cursor": cursor} if cursor else {})
        page = client.get(f"/api/v1/runs/{run_id}/spans", params=params).json()
        collected += page["items"]
        cursor = page["next_cursor"]
        if not page["has_more"]:
            break
    assert collected == everything and len(everything) > 2


def test_spans_refuse_a_cursor_that_was_not_given(finished_run):
    runs_dir, run_id = finished_run
    client = TestClient(create_app(runs_dir))
    for text in ("abc", "1"):  # 数でない値と、行の途中の位置
        answer = client.get(f"/api/v1/runs/{run_id}/spans", params={"cursor": text.encode().hex()})
        assert answer.status_code == 400
        assert answer.json()["code"] == "invalid_cursor"


def test_runs_are_listed_page_by_page(finished_run):
    runs_dir, run_id = finished_run
    second = runs_dir / "20990101-000000-book-ffff"
    second.mkdir()
    record = json.loads((runs_dir / run_id / "run.json").read_text(encoding="utf-8"))
    record |= {"run_id": second.name, "started_at": "2099-01-01T00:00:00+00:00"}
    (second / "run.json").write_text(json.dumps(record), encoding="utf-8")
    client = TestClient(create_app(runs_dir))
    first = client.get("/api/v1/runs", params={"limit": 1}).json()
    assert [run["run_id"] for run in first["items"]] == [second.name]
    rest = client.get("/api/v1/runs", params={"limit": 1, "cursor": first["next_cursor"]}).json()
    assert [run["run_id"] for run in rest["items"]] == [run_id]
    assert rest["next_cursor"] is None


def test_api_refuses_paths_outside_runs(finished_run):
    runs_dir, run_id = finished_run
    client = TestClient(create_app(runs_dir))
    assert client.get("/api/v1/runs/..%2F..%2Fetc").status_code == 404
    assert client.get(f"/api/v1/runs/{run_id}/sessions/..%2Frun.json").status_code == 404


@pytest.mark.parametrize("old_value", ["missing", None])
def test_runs_recorded_with_null_or_missing_fields_fit_the_api(finished_run, old_value):
    """古い run.json は wait_values・resumed_at が欠けるか null。読む層でそろえる（#498）。"""
    runs_dir, run_id = finished_run
    path = runs_dir / run_id / "run.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    for key in ("wait_values", "resumed_at"):
        if old_value == "missing":
            record.pop(key)
        else:
            record[key] = None
    path.write_text(json.dumps(record), encoding="utf-8")
    client = TestClient(create_app(runs_dir))

    listed = client.get("/api/v1/runs")
    detail = client.get(f"/api/v1/runs/{run_id}")

    assert listed.status_code == 200 and detail.status_code == 200
    assert listed.json()["items"][0]["wait_values"] == {}
    assert detail.json()["run"]["wait_values"] == {}
    assert detail.json()["run"]["resumed_at"] == []
