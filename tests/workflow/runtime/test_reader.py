"""runs/ を読む層（workflow/runtime/reader.py）。"""

import json

from textbook_creator.workflow.runtime.reader import RunReader, shared_reader, subtree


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


def test_shared_reader_returns_the_same_reader_for_the_same_folder(tmp_path):
    runs_dir = tmp_path / "runs"
    runs_dir.mkdir()
    assert shared_reader(runs_dir) is shared_reader(runs_dir / ".." / "runs")
    assert shared_reader(runs_dir) is not shared_reader(tmp_path)


def test_totals_are_not_recomputed_while_spans_do_not_grow(tmp_path, monkeypatch):
    """同じ読み手を使い回すと、spans.jsonl が伸びないかぎり読み直さない（#205）。"""
    runs_dir = tmp_path / "runs"
    write_run(runs_dir, "20261210-000000-write-0001")
    spans_path = runs_dir / "20261210-000000-write-0001" / "spans.jsonl"
    spans_path.write_text('{"name": "run", "attributes": {}}\n', encoding="utf-8")
    reader = shared_reader(runs_dir)
    calls: list[str] = []
    original = RunReader.spans

    def counting_spans(self, run_id, *args, **kwargs):
        calls.append(run_id)
        return original(self, run_id, *args, **kwargs)

    monkeypatch.setattr(RunReader, "spans", counting_spans)
    reader.list_runs()
    reader.list_runs()
    assert len(calls) == 1
    with spans_path.open("a", encoding="utf-8") as spans:
        spans.write('{"name": "node", "attributes": {}}\n')
    shared_reader(runs_dir).list_runs()
    assert len(calls) == 2


# ---- 仕事の単位のトレース（#349） ----


async def run_book(tmp_path, registry):
    from support import FakeAgent

    from textbook_creator.workflow.runtime import Runner, RunnerSettings

    registry.gate_script.extend(["failed", "passed"])  # ch01 は周 2 で合格
    agent = FakeAgent({"writer": ["done", "done", "done"]})
    settings = RunnerSettings(
        runs_dir=tmp_path / "runs", trace_context_keys=("chapter_id", "round")
    )
    report = await Runner(registry, tmp_path, settings, agent_executor=agent).start("book")
    return RunReader(tmp_path / "runs"), report.run_id


async def test_trace_units_are_the_attempts_of_unit_graphs(tmp_path, registry):
    reader, run_id = await run_book(tmp_path, registry)
    units = reader.trace_units(run_id, frozenset({"chapter"}))
    assert [unit["context"]["chapter_id"] for unit in units] == ["ch01", "ch02"]
    first = units[0]
    assert first["graph"] == "chapter" and first["run_id"] == run_id
    assert first["outcome"] == "passed" and first["status"] == "ok" and not first["running"]
    assert first["roles"] == ["writer"]
    assert first["context"]["round"] == 2  # 周は、入れ子の中でいちばん大きい値
    spans = reader.unit_spans(run_id, first["span_id"])
    assert spans[0]["span_id"] == first["span_id"]
    assert [span["name"] for span in spans].count("invoke_agent writer") == 2
    assert all(span["trace_id"] == first["trace_id"] for span in spans)


async def test_runs_before_trace_units_are_cut_by_the_subgraph_spans(tmp_path, registry):
    """#348 より前の記録（1 実行 1 トレース、単位の印なし）も、子グラフの段で試行に分ける。"""
    reader, run_id = await run_book(tmp_path, registry)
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
    units = RunReader(tmp_path / "runs").trace_units(run_id, frozenset({"chapter"}))
    assert [unit["context"]["chapter_id"] for unit in units] == ["ch01", "ch02"]
    assert units[0]["trace_id"] == "0" * 32


async def test_an_unknown_unit_span_is_refused(tmp_path, registry):
    reader, run_id = await run_book(tmp_path, registry)
    import pytest

    from textbook_creator.workflow.runtime.reader import UnknownRunError

    with pytest.raises(UnknownRunError):
        reader.unit_spans(run_id, "ffffffffffffffff")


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
