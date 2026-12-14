"""runs/ の実行の状態を読む層（workflow/runtime/reader.py）。

スパンの記録は観測の基盤が読む（#503）。
"""

import json

from evertome.workflow.runtime.reader import shared_reader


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


def test_shared_reader_returns_the_same_reader_for_the_same_folder(tmp_path):
    runs_dir = tmp_path / "runs"
    runs_dir.mkdir()
    assert shared_reader(runs_dir) is shared_reader(runs_dir / ".." / "runs")
    assert shared_reader(runs_dir) is not shared_reader(tmp_path)


def test_list_runs_reads_only_the_run_records(tmp_path):
    """実行の一覧はエンジンの記録だけ（合計は観測の基盤が足す）。"""
    runs_dir = tmp_path / "runs"
    write_run(runs_dir, "20261210-000000-write-0001")
    runs = shared_reader(runs_dir).list_runs()
    assert [run["run_id"] for run in runs] == ["20261210-000000-write-0001"]
    assert "totals" not in runs[0]
