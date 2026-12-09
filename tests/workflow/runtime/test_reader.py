"""runs/ を読む層（workflow/runtime/reader.py）。"""

import json

from textbook_creator.workflow.runtime.reader import RunReader, shared_reader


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
