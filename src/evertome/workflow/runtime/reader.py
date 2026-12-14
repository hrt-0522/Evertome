"""runs/ の実行の状態のファイルを読むだけの層。ダッシュボードはここ以外から実行器に触れない。

スパンの記録（spans.jsonl・live.json の中のスパン）を読み、集計するのは観測の基盤
（#503。ADR 0091）。
"""

import re
import threading
from pathlib import Path
from typing import Any

from evertome.common.files import read_json
from evertome.workflow.runtime.run_store import RUN_FILE, read_run_record

RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
STATE_FILES = ("run.json", "graph.json", "checkpoint.json", "live.json", "domain.json")


class UnknownRunError(LookupError):
    pass


class RunReader:
    def __init__(self, runs_dir: Path) -> None:
        self.runs_dir = runs_dir.resolve()

    def run_dir(self, run_id: str) -> Path:
        """実行 ID を検査してからフォルダを返す（runs/ の外は読ませない）。"""
        if not RUN_ID_PATTERN.match(run_id):
            raise UnknownRunError(run_id)
        path = (self.runs_dir / run_id).resolve()
        if path.parent != self.runs_dir or not (path / "run.json").exists():
            raise UnknownRunError(run_id)
        return path

    def list_runs(self) -> list[dict[str, Any]]:
        """実行の記録（run.json）の一覧（新しく始めた順）。"""
        runs = []
        if not self.runs_dir.exists():
            return runs
        for path in self.runs_dir.iterdir():
            record = read_run_record(path / RUN_FILE) if path.is_dir() else None
            if record is None:
                continue
            runs.append(record)
        return sorted(runs, key=lambda run: (run["started_at"], run["run_id"]), reverse=True)

    def detail(self, run_id: str) -> dict[str, Any]:
        run_dir = self.run_dir(run_id)
        detail = {name.removesuffix(".json"): read_json(run_dir / name) for name in STATE_FILES}
        detail["run"] = read_run_record(run_dir / RUN_FILE)
        return detail

    def signature(self, run_id: str) -> dict[str, tuple[int, int]]:
        """ファイルが変わったかを見分ける印（更新時刻と大きさ）。"""
        run_dir = self.run_dir(run_id)
        marks = {}
        for name in (*STATE_FILES, "spans.jsonl"):
            path = run_dir / name
            stat = path.stat() if path.exists() else None
            marks[name] = (stat.st_mtime_ns, stat.st_size) if stat else (0, 0)
        return marks


_shared_readers: dict[Path, RunReader] = {}
_shared_readers_lock = threading.Lock()


def shared_reader(runs_dir: Path) -> RunReader:
    """同じ runs/ には同じ RunReader を返す（#205。合計のキャッシュは観測の基盤が持つ）。

    画面のサーバーは、本の一覧（5 秒ごと）・本の画面（3 秒ごと）・見回り（5 秒ごと）のたびに
    最新の実行を探す。そのたびに作り直すと、全部の実行の spans.jsonl を毎回読み直してしまう。
    """
    key = runs_dir.resolve()
    with _shared_readers_lock:
        reader = _shared_readers.get(key)
        if reader is None:
            reader = _shared_readers[key] = RunReader(key)
        return reader
