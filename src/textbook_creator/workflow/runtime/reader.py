"""runs/ のファイルを読むだけの層。ダッシュボードはここ以外から実行器に触れない。"""

import json
import re
import threading
from pathlib import Path
from typing import Any

from textbook_creator.common.files import read_json
from textbook_creator.workflow.tracing.metrics import summarize_run_totals

RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
STATE_FILES = ("run.json", "graph.json", "checkpoint.json", "live.json", "domain.json")


class UnknownRunError(LookupError):
    pass


class InvalidOffsetError(ValueError):
    """スパンを読む位置が、行の頭ではない（前に返した位置ではない）。"""


class RunReader:
    def __init__(self, runs_dir: Path) -> None:
        self.runs_dir = runs_dir.resolve()
        self.totals_cache: dict[str, tuple[int, dict[str, Any]]] = {}

    def run_dir(self, run_id: str) -> Path:
        """実行 ID を検査してからフォルダを返す（runs/ の外は読ませない）。"""
        if not RUN_ID_PATTERN.match(run_id):
            raise UnknownRunError(run_id)
        path = (self.runs_dir / run_id).resolve()
        if path.parent != self.runs_dir or not (path / "run.json").exists():
            raise UnknownRunError(run_id)
        return path

    def list_runs(self) -> list[dict[str, Any]]:
        runs = []
        if not self.runs_dir.exists():
            return runs
        for path in self.runs_dir.iterdir():
            record = read_json(path / "run.json") if path.is_dir() else None
            if record is None:
                continue
            runs.append({**record, "totals": self.totals(path)})
        return sorted(runs, key=lambda run: (run["started_at"], run["run_id"]), reverse=True)

    def totals(self, run_dir: Path) -> dict[str, Any]:
        """実行ごとの合計。spans.jsonl が伸びたときだけ計算し直す。"""
        spans_path = run_dir / "spans.jsonl"
        size = spans_path.stat().st_size if spans_path.exists() else 0
        cached = self.totals_cache.get(run_dir.name)
        if cached and cached[0] == size:
            return cached[1]
        totals = summarize_run_totals(self.spans(run_dir.name)[0] if size else [])
        self.totals_cache[run_dir.name] = (size, totals)
        return totals

    def detail(self, run_id: str) -> dict[str, Any]:
        run_dir = self.run_dir(run_id)
        return {name.removesuffix(".json"): read_json(run_dir / name) for name in STATE_FILES}

    def spans(self, run_id: str, offset: int = 0) -> tuple[list[dict[str, Any]], int]:
        """offset（バイト）から先のスパンと、次に読む位置。追記だけなので差分で読める。"""
        records, next_offset, _ = self.span_page(run_id, offset)
        return records, next_offset

    def span_page(
        self, run_id: str, offset: int = 0, limit: int | None = None
    ) -> tuple[list[dict[str, Any]], int, bool]:
        """offset から limit 個までのスパン、次に読む位置、書き終えたスパンがまだ残っているか。

        offset は前に返した位置（行の頭）であること。行の途中なら InvalidOffsetError。
        """
        path = self.run_dir(run_id) / "spans.jsonl"
        if not path.exists():
            if offset > 0:
                raise InvalidOffsetError(offset)
            return [], 0, False
        with path.open("rb") as file:
            if offset > 0:
                file.seek(offset - 1)
                if file.read(1) != b"\n":
                    raise InvalidOffsetError(offset)
            file.seek(offset)
            data = file.read()
        complete = data[: data.rfind(b"\n") + 1]  # 書きかけの行は次回に回す
        lines = complete.splitlines(keepends=True)
        has_more = limit is not None and len(lines) > limit
        if has_more:
            lines = lines[:limit]
        records = [json.loads(line) for line in lines if line.strip()]
        return records, offset + sum(len(line) for line in lines), has_more

    def session_log(self, run_id: str, log_name: str, tail: int = 300) -> list[Any]:
        if not re.match(r"^[A-Za-z0-9._-]+\.jsonl$", log_name):
            raise UnknownRunError(log_name)
        path = self.run_dir(run_id) / "sessions" / log_name
        if not path.exists():
            raise UnknownRunError(log_name)
        lines = path.read_text(encoding="utf-8").splitlines()[-tail:]
        return [json.loads(line) for line in lines if line.strip()]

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
    """同じ runs/ には同じ RunReader を返す（実行ごとの合計のキャッシュを効かせる。#205）。

    画面のサーバーは、本の一覧（5 秒ごと）・本の画面（3 秒ごと）・見回り（5 秒ごと）のたびに
    最新の実行を探す。そのたびに作り直すと、全部の実行の spans.jsonl を毎回読み直してしまう。
    """
    key = runs_dir.resolve()
    with _shared_readers_lock:
        reader = _shared_readers.get(key)
        if reader is None:
            reader = _shared_readers[key] = RunReader(key)
        return reader
