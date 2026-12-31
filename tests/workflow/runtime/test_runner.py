import json

from support import FakeAgent, FakeClock, rate_limited

from evertome.workflow.model import NodeResult
from evertome.workflow.runtime import RateLimited, Runner, RunnerSettings, WaitPolicy


class RecordingNotifier:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def notify(self, title, message, run_id=None) -> None:
        self.messages.append((title, message))


def make_runner(
    tmp_path,
    registry,
    agent,
    clock: FakeClock | None = None,
    notifier: RecordingNotifier | None = None,
    **settings,
):
    clock = clock or FakeClock()
    return Runner(
        registry,
        tmp_path,
        RunnerSettings(
            runs_dir=tmp_path / "runs",
            stop_file=tmp_path / "STOP",
            trace_context_keys=("chapter_id", "round"),
            **settings,
        ),
        agent_executor=agent,
        sleep=clock.sleep,
        clock=clock,
        notifier=notifier or RecordingNotifier(),
    )


def read_spans(run_dir):
    return [json.loads(line) for line in (run_dir / "spans.jsonl").read_text().splitlines()]


async def test_book_runs_to_completion_with_retry_round(tmp_path, registry):
    registry.gate_script.extend(["failed", "passed"])  # ch01 は周 2 で合格
    agent = FakeAgent({"writer": ["done", "done", "done"]})
    report = await make_runner(tmp_path, registry, agent).start("book")

    assert report.status == "completed" and report.outcome == "completed"
    assert registry.chapters["done"] == [("ch01", "passed@2"), ("ch02", "passed@1")]
    rounds_seen = [context["round"] for _, context in agent.calls]
    assert rounds_seen == [1, 2, 1]  # 章が変わると周は 1 から

    run_dir = tmp_path / "runs" / report.run_id
    checkpoint = json.loads((run_dir / "checkpoint.json").read_text())
    assert checkpoint["edge_counts"]["chapter:gate→prepare_round"] == 1
    spans = read_spans(run_dir)
    writer_spans = [span for span in spans if span["name"] == "invoke_agent writer"]
    assert writer_spans[0]["attributes"]["graphloop.context.chapter_id"] == "ch01"
    assert writer_spans[1]["attributes"]["graphloop.context.round"] == 2
    by_id = {span["span_id"]: span for span in spans}
    chapter_graph = by_id[writer_spans[0]["parent_span_id"]]
    assert chapter_graph["name"] == "invoke_workflow chapter"
    assert by_id[chapter_graph["parent_span_id"]]["name"] == "subgraph chapter"
    assert all(span["end_time"] for span in spans)
    domain = json.loads((run_dir / "domain.json").read_text())
    assert domain["rows"][0] == ["ch01", "passed@2"]


async def test_stop_file_stops_between_nodes_and_resume_continues(tmp_path, registry):
    agent = FakeAgent({"writer": ["done", "done"]})
    runner = make_runner(tmp_path, registry, agent)
    (tmp_path / "STOP").touch()
    first = await runner.start("book")
    assert first.status == "stopped"
    run_dir = tmp_path / "runs" / first.run_id
    assert json.loads((run_dir / "checkpoint.json").read_text())["frames"][0]["node"] == (
        "chapter_attempt"
    )

    (tmp_path / "STOP").unlink()
    second = await runner.resume(first.run_id)
    assert second.status == "completed"
    assert [name for name, _ in agent.calls] == ["writer", "writer"]
    record = json.loads((run_dir / "run.json").read_text())
    assert len(record["resumed_at"]) == 1


def traces(spans):
    """トレース ID ごとのスパンの名前（記録した順）。"""
    grouped: dict[str, list[str]] = {}
    for span in spans:
        grouped.setdefault(span["trace_id"], []).append(span["name"])
    return grouped


async def test_each_attempt_of_an_own_trace_subgraph_is_its_own_trace(tmp_path, registry):
    """仕事の単位（own_trace のグラフ）に入るたびに新しいトレースを始め、実行のトレースとリンクで
    両方向につなぐ（#348）。spans.jsonl では、今の画面の木のために親も残す。"""
    registry.gate_script.extend(["failed", "passed"])  # ch01 は周 2 で合格
    agent = FakeAgent({"writer": ["done", "done", "done"]})
    report = await make_runner(tmp_path, registry, agent).start("book")
    spans = read_spans(tmp_path / "runs" / report.run_id)
    by_id = {span["span_id"]: span for span in spans}

    root = next(span for span in spans if span["name"] == "invoke_workflow book")
    units = [span for span in spans if span["name"] == "invoke_workflow chapter"]
    assert len(units) == 2  # 章 2 つの試行
    assert len({unit["trace_id"] for unit in units} | {root["trace_id"]}) == 3
    grouped = traces(spans)
    # 試行の中の周・執筆・関門は、試行のトレースに入る。実行のトレースには入らない
    assert grouped[units[0]["trace_id"]].count("invoke_agent writer") == 2
    assert "invoke_agent writer" not in grouped[root["trace_id"]]

    for unit in units:
        assert unit["attributes"]["graphloop.trace.unit"] == "chapter"
        assert unit["attributes"]["graphloop.context.chapter_id"] in ("ch01", "ch02")
        caller = by_id[unit["parent_span_id"]]
        assert caller["name"] == "subgraph chapter" and caller["trace_id"] == root["trace_id"]
        assert unit["links"] == [{"trace_id": caller["trace_id"], "span_id": caller["span_id"]}]
        assert {"trace_id": unit["trace_id"], "span_id": unit["span_id"]} in caller["links"]
    assert root["links"] == []


async def test_resuming_inside_an_attempt_keeps_its_trace(tmp_path, registry):
    agent = FakeAgent({"writer": [rate_limited(3 * 24 * 3600, FakeClock().now), "done", "done"]})
    policy = WaitPolicy(max_wait_seconds=6 * 3600)
    runner = make_runner(tmp_path, registry, agent, wait=policy)
    first = await runner.start("book")
    assert first.status == "paused"
    run_dir = tmp_path / "runs" / first.run_id
    [frame_trace] = [
        frame["trace_id"]
        for frame in json.loads((run_dir / "checkpoint.json").read_text())["frames"]
        if frame["graph"] == "chapter"
    ]
    second = await make_runner(tmp_path, registry, agent).resume(first.run_id)
    assert second.status == "completed"
    spans = read_spans(run_dir)
    ch01_writers = [
        span
        for span in spans
        if span["name"] == "invoke_agent writer"
        and span["attributes"]["graphloop.context.chapter_id"] == "ch01"
    ]
    assert {span["trace_id"] for span in ch01_writers} == {frame_trace}


async def test_rate_limit_waits_until_reset_without_counting_attempt(tmp_path, registry):
    clock = FakeClock()
    agent = FakeAgent({"writer": [rate_limited(3600, clock.now), "done", "done"]})
    report = await make_runner(tmp_path, registry, agent, clock).start("book")

    assert report.status == "completed"
    assert sum(clock.slept) == 3600 + 60  # 戻る時刻と余裕の 60 秒
    assert max(clock.slept) <= 60  # 60 秒ごとに確かめる
    spans = read_spans(tmp_path / "runs" / report.run_id)
    waits = [span for span in spans if span["name"] == "wait rate_limit"]
    assert waits and waits[0]["attributes"]["graphloop.wait.limit_type"] == "five_hour"


async def test_weekly_limit_waits_days_and_notifies_instead_of_stopping(tmp_path, registry):
    clock = FakeClock()
    notifier = RecordingNotifier()
    agent = FakeAgent(
        {
            "writer": [
                rate_limited(3 * 24 * 3600, clock.now, "seven_day"),
                "done",
                "done",
            ]
        }
    )
    runner = make_runner(tmp_path, registry, agent, clock, notifier)
    report = await runner.start("book")

    assert report.status == "completed"
    assert sum(clock.slept) == 3 * 24 * 3600 + 60
    titles = [title for title, _ in notifier.messages]
    assert titles[0] == "book：利用枠の上限で待っています"
    assert titles[-1] == "book：終わりました"


async def test_configured_limits_still_pause(tmp_path, registry):
    clock = FakeClock()
    agent = FakeAgent({"writer": [rate_limited(3 * 24 * 3600, clock.now)]})
    policy = WaitPolicy(max_wait_seconds=6 * 3600)
    report = await make_runner(tmp_path, registry, agent, clock, wait=policy).start("book")
    assert report.status == "paused"
    record = json.loads((tmp_path / "runs" / report.run_id / "run.json").read_text())
    assert record["wait_until"].startswith("2026-11-10")
    assert clock.slept == []


async def test_undeclared_outcome_fails_the_run(tmp_path, registry):
    agent = FakeAgent({"writer": ["maybe"]})
    report = await make_runner(tmp_path, registry, agent).start("book")
    assert report.status == "failed"
    assert "宣言していない札 maybe" in report.error


async def test_resume_refuses_changed_graph_version(tmp_path, registry):
    import dataclasses

    import pytest

    runner = make_runner(tmp_path, registry, FakeAgent({"writer": ["done"]}))
    (tmp_path / "STOP").touch()
    first = await runner.start("book")
    registry.graphs["chapter"] = dataclasses.replace(registry.graphs["chapter"], version="2")
    with pytest.raises(ValueError, match="バージョンが変わっています"):
        await runner.resume(first.run_id)


async def test_cancel_interrupts_running_agent_and_keeps_checkpoint(tmp_path, registry):
    import asyncio

    started = asyncio.Event()

    class HangingAgent:
        async def __call__(self, node_context, role):
            started.set()
            await asyncio.Event().wait()

        def preflight(self, registry, graph_names):
            return []

    runner = make_runner(tmp_path, registry, HangingAgent())
    task = asyncio.create_task(runner.start("book"))
    await started.wait()
    task.cancel()
    report = await task
    assert report.status == "stopped"
    run_dir = tmp_path / "runs" / report.run_id
    checkpoint = json.loads((run_dir / "checkpoint.json").read_text())
    assert checkpoint["frames"][-1]["node"] == "writer"  # 再開するとここから
    writer = [span for span in read_spans(run_dir) if span["name"] == "invoke_agent writer"]
    assert writer[0]["status"] == "interrupted"
    assert not (tmp_path / "runs" / "LOCK").exists()


def test_second_run_is_refused_while_locked(tmp_path):
    import os

    import pytest

    from evertome.workflow.runtime import RunLock, RunLockedError

    (tmp_path / "LOCK").write_text(str(os.getppid()))  # 生きている別のプロセス
    with pytest.raises(RunLockedError):
        with RunLock(tmp_path):
            pass


def daemon_app(tmp_path, registry, fresh: frozenset[str]):
    from evertome.generation.application.loops import DomainApp

    return DomainApp(
        name="book",
        project_root=tmp_path,
        build_registry=lambda: registry,
        settings=RunnerSettings(runs_dir=tmp_path / "runs", stop_file=tmp_path / "STOP"),
        entry_graph="book",
        fresh_on_version_change=fresh,
    )


def stopped_run_with_old_graph(tmp_path, registry):
    """止めた実行を作り、そのあとコードの更新でグラフのバージョンが変わったことにする。"""
    import asyncio
    import dataclasses

    runner = make_runner(tmp_path, registry, FakeAgent({"writer": ["done"] * 20}))
    (tmp_path / "STOP").touch()
    first = asyncio.run(runner.start("book"))
    (tmp_path / "STOP").unlink()
    registry.graphs["chapter"] = dataclasses.replace(registry.graphs["chapter"], version="2")
    return runner, first.run_id


def test_daemon_starts_a_new_run_when_the_graph_version_changed(tmp_path, registry):
    from evertome.generation.application.loops import run_daemon

    runner, old_run = stopped_run_with_old_graph(tmp_path, registry)
    run_daemon(daemon_app(tmp_path, registry, frozenset({"book"})), runner)
    old = json.loads((tmp_path / "runs" / old_run / "run.json").read_text())
    assert old["status"] == "stopped" and "始め直した" in old["error"]
    runs = [path.name for path in (tmp_path / "runs").iterdir() if path.is_dir()]
    assert len(runs) == 2  # 新しい実行を始めた（同じ実行を続きから動かそうとし続けない）


def test_daemon_closes_the_run_and_notifies_when_restart_is_not_safe(tmp_path, registry):
    from evertome.generation.application.loops import run_daemon

    runner, old_run = stopped_run_with_old_graph(tmp_path, registry)
    run_daemon(daemon_app(tmp_path, registry, frozenset()), runner)
    old = json.loads((tmp_path / "runs" / old_run / "run.json").read_text())
    assert old["status"] == "failed" and "バージョンが変わっています" in old["error"]
    assert "続きから動かせない" in runner.notifier.messages[-1][0]


async def test_node_note_code_and_values_go_to_the_span(tmp_path, registry):
    """ノードが言い方の code と値を返したら、文と一緒にスパンに残す（画面が言い直す。#470）。"""
    agent = FakeAgent(
        {
            "writer": [
                NodeResult(
                    "done",
                    note="2 周目",
                    note_code="round",
                    note_values={"round": 2, "parts": [{"code": "x", "values": {}}]},
                ),
                "done",
            ]
        }
    )
    report = await make_runner(tmp_path, registry, agent).start("book")

    spans = read_spans(tmp_path / "runs" / report.run_id)
    writer = next(span for span in spans if span["name"] == "invoke_agent writer")
    assert writer["attributes"]["graphloop.note"] == "2 周目"
    assert writer["attributes"]["graphloop.note_code"] == "round"
    assert json.loads(writer["attributes"]["graphloop.note_values"]) == {
        "round": 2,
        "parts": [{"code": "x", "values": {}}],
    }
    plain = [span for span in spans if span["name"] == "invoke_agent writer"][1]
    assert "graphloop.note_code" not in plain["attributes"]


async def test_run_attributes_go_on_the_root_span(tmp_path, registry):
    """組み立てる側が渡した属性（本の言葉の印など）を、実行の頭のスパンに付ける（#512）。
    エンジンは中身を知らない。"""
    agent = FakeAgent({"writer": ["done", "done"]})
    runner = make_runner(tmp_path, registry, agent, run_attributes={"example.version": "abc"})
    report = await runner.start("book")
    spans = read_spans(tmp_path / "runs" / report.run_id)
    root = next(span for span in spans if span["parent_span_id"] is None)
    assert root["attributes"]["example.version"] == "abc"


async def test_a_lost_network_waits_without_counting_and_says_why(tmp_path, registry):
    clock = FakeClock()
    notifier = RecordingNotifier()
    lost = [RateLimited("つながらない", limit_type="network") for _ in range(8)]
    agent = FakeAgent({"writer": [*lost, "done", "done"]})
    report = await make_runner(tmp_path, registry, agent, clock, notifier).start("book")

    assert report.status == "completed"
    titles = [title for title, _ in notifier.messages]
    assert titles == ["book：ネットにつながらないので待っています", "book：終わりました"]
