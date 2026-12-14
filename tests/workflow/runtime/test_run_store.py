"""実行の記録（run.json）を読み書きする RunStore。"""

import json

import pytest

from evertome.workflow.runtime.run_store import RunStore


@pytest.mark.parametrize("old_value", ["missing", None])
def test_an_old_record_is_loaded_with_defaults(tmp_path, old_value):
    """古い run.json は wait_values・resumed_at が欠けるか null。既定値で読む（#498）。"""
    store = RunStore(tmp_path / "runs")
    run_dir = store.run_dir("20261201-000000-plan-0001")
    run_dir.mkdir(parents=True)
    record = {
        "run_id": "20261201-000000-plan-0001",
        "graph": "plan",
        "graph_version": "1",
        "status": "completed",
        "started_at": "2026-12-01T00:00:00+00:00",
        "updated_at": "2026-12-01T00:10:00+00:00",
    }
    if old_value is None:
        record |= {"wait_values": None, "resumed_at": None}
    (run_dir / "run.json").write_text(json.dumps(record), encoding="utf-8")

    loaded = store.load_run("20261201-000000-plan-0001")

    assert loaded.wait_values == {} and loaded.resumed_at == []
