"""観測の基盤：実行の記録（spans.jsonl・live.json）を読み、集計する（#503。ADR 0091）。

エンジンの実行の状態（run.json など）は workflow/runtime/reader.py が読み、スパンの記録は
観測の基盤が読む。観測の基盤はエンジンを import しない。
"""

import json

import pytest

from evertome.entrypoints.observing import shared_run_telemetry
from evertome.observability.adapters.span_files import SpanFiles
from evertome.observability.application.runs import RunTelemetry
from evertome.observability.domain.ports import UnknownRecordError
from evertome.observability.domain.units import subtree


def write_run(runs_dir, run_id: str) -> None:
    run_dir = runs_dir / run_id
    run_dir.mkdir(parents=True)
    (run_dir / "run.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "graph": "write",
                "status": "completed",
                "started_at": "2026-12-10T00:00:00+09:00",
            }
        ),
        encoding="utf-8",
    )
    (run_dir / "spans.jsonl").write_text("", encoding="utf-8")


def test_shared_telemetry_is_the_same_for_the_same_folder(tmp_path):
    runs_dir = tmp_path / "runs"
    runs_dir.mkdir()
    assert shared_run_telemetry(runs_dir) is shared_run_telemetry(runs_dir / ".." / "runs")
    assert shared_run_telemetry(runs_dir) is not shared_run_telemetry(tmp_path)


def test_totals_are_not_recomputed_while_spans_do_not_grow(tmp_path, monkeypatch):
    """同じものを使い回すと、spans.jsonl が伸びないかぎり読み直さない（#205）。"""
    runs_dir = tmp_path / "runs"
    run_id = "20261210-000000-write-0001"
    write_run(runs_dir, run_id)
    spans_path = runs_dir / run_id / "spans.jsonl"
    spans_path.write_text('{"name": "run", "attributes": {}}\n', encoding="utf-8")
    telemetry = shared_run_telemetry(runs_dir)
    calls: list[str] = []
    original = SpanFiles.finished_spans

    def counting_spans(self, run_id):
        calls.append(run_id)
        return original(self, run_id)

    monkeypatch.setattr(SpanFiles, "finished_spans", counting_spans)
    telemetry.totals(run_id)
    telemetry.totals(run_id)
    assert len(calls) == 1
    with spans_path.open("a", encoding="utf-8") as spans:
        spans.write('{"name": "node", "attributes": {}}\n')
    shared_run_telemetry(runs_dir).totals(run_id)
    assert len(calls) == 2


def test_an_unknown_run_is_refused(tmp_path):
    telemetry = RunTelemetry(SpanFiles(tmp_path / "runs"))
    with pytest.raises(UnknownRecordError):
        telemetry.span_page("../outside", 0, None)


# ---- 仕事の単位のトレース（#349） ----


async def run_book(tmp_path, registry):
    from support import FakeAgent

    from evertome.workflow.runtime import Runner, RunnerSettings

    registry.gate_script.extend(["failed", "passed"])  # ch01 は周 2 で合格
    agent = FakeAgent({"writer": ["done", "done", "done"]})
    settings = RunnerSettings(
        runs_dir=tmp_path / "runs", trace_context_keys=("chapter_id", "round")
    )
    report = await Runner(registry, tmp_path, settings, agent_executor=agent).start("book")
    return RunTelemetry(SpanFiles(tmp_path / "runs")), report.run_id


async def test_trace_units_are_the_attempts_of_unit_graphs(tmp_path, registry):
    telemetry, run_id = await run_book(tmp_path, registry)
    units = telemetry.trace_units(run_id, frozenset({"chapter"}))
    assert [unit["context"]["chapter_id"] for unit in units] == ["ch01", "ch02"]
    first = units[0]
    assert first["graph"] == "chapter" and first["run_id"] == run_id
    assert first["outcome"] == "passed" and first["status"] == "ok" and not first["running"]
    assert first["roles"] == ["writer"]
    assert first["context"]["round"] == 2  # 周は、入れ子の中でいちばん大きい値
    spans = telemetry.unit_spans(run_id, first["span_id"])
    assert spans[0]["span_id"] == first["span_id"]
    assert [span["name"] for span in spans].count("invoke_agent writer") == 2
    assert all(span["trace_id"] == first["trace_id"] for span in spans)


async def test_runs_before_trace_units_are_cut_by_the_subgraph_spans(tmp_path, registry):
    """#348 より前の記録（1 実行 1 トレース、単位の印なし）も、子グラフの段で試行に分ける。"""
    _telemetry, run_id = await run_book(tmp_path, registry)
    spans_path = tmp_path / "runs" / run_id / "spans.jsonl"
    old = []
    for line in spans_path.read_text(encoding="utf-8").splitlines():
        span = json.loads(line)
        span["trace_id"] = "0" * 32
        span.pop("links", None)
        span["attributes"].pop("graphloop.trace.unit", None)
        if span["name"] == "invoke_workflow chapter":
            span["attributes"] = {
                key: value
                for key, value in span["attributes"].items()
                if not key.startswith("graphloop.context.")
            }
        old.append(json.dumps(span, ensure_ascii=False))
    spans_path.write_text("\n".join(old) + "\n", encoding="utf-8")
    units = RunTelemetry(SpanFiles(tmp_path / "runs")).trace_units(run_id, frozenset({"chapter"}))
    assert [unit["context"]["chapter_id"] for unit in units] == ["ch01", "ch02"]
    assert units[0]["trace_id"] == "0" * 32


async def test_an_unknown_unit_span_is_refused(tmp_path, registry):
    telemetry, run_id = await run_book(tmp_path, registry)
    with pytest.raises(UnknownRecordError):
        telemetry.unit_spans(run_id, "ffffffffffffffff")


async def test_metrics_count_the_agents_of_the_run(tmp_path, registry):
    telemetry, run_id = await run_book(tmp_path, registry)
    metrics = telemetry.metrics(run_id)
    assert metrics["by_role"]["writer"]["count"] == 3
    assert metrics["totals"]["count"] == 3


def test_subtree_puts_the_parent_first_when_start_times_tie():
    """頭と子の始めた時刻が同じでも、頭を先にする（#411。span_id の乱数で順が変わらない）。"""
    by_id = {
        "ffff": {"span_id": "ffff", "start_time": 100},
        "0000": {"span_id": "0000", "parent_span_id": "ffff", "start_time": 100},
        "0001": {"span_id": "0001", "parent_span_id": "0000", "start_time": 100},
        "aaaa": {"span_id": "aaaa", "parent_span_id": "ffff", "start_time": 110},
    }
    children = {"ffff": ["0000", "aaaa"], "0000": ["0001"]}
    spans = subtree("ffff", by_id, children)
    assert [span["span_id"] for span in spans] == ["ffff", "0000", "0001", "aaaa"]
