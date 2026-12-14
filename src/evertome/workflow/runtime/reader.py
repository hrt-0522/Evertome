"""runs/ のファイルを読むだけの層。ダッシュボードはここ以外から実行器に触れない。"""

import json
import re
import threading
from pathlib import Path
from typing import Any

from evertome.common.files import read_json
from evertome.contracts import telemetry as semconv
from evertome.workflow.runtime.run_store import RUN_FILE, read_run_record
from evertome.workflow.tracing.metrics import summarize_run_totals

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
        # 実行ごとのスパンの索引（spans.jsonl と live.json が変わったときだけ作り直す）
        self.unit_cache: dict[str, tuple[Any, dict[str, Any]]] = {}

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
            record = read_run_record(path / RUN_FILE) if path.is_dir() else None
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
        detail = {name.removesuffix(".json"): read_json(run_dir / name) for name in STATE_FILES}
        detail["run"] = read_run_record(run_dir / RUN_FILE)
        return detail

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

    # ---- 仕事の単位のトレース（#348・#349） ----

    def trace_units(self, run_id: str, unit_graphs: frozenset[str]) -> list[dict[str, Any]]:
        """実行の中の仕事の単位（章の 1 試行など）の要約を、始めた順に返す。

        単位の頭は、graphloop.trace.unit の付いたグラフのスパン。それがない前の記録（#348 より前）
        では、unit_graphs のグラフに子グラフとして入ったスパン（親が subgraph のノード）を頭にする。
        文脈（graphloop.context.*）は頭と入れ子から集め、数はいちばん大きい値、ほかは最初の値にする。
        """
        index = self.span_index(run_id)
        units = index["units"].get(unit_graphs)
        if units is None:
            units = find_units(run_id, index["by_id"], index["children"], unit_graphs)
            index["units"][unit_graphs] = units
        return units

    def unit_spans(self, run_id: str, span_id: str) -> list[dict[str, Any]]:
        """単位 1 つのスパン（頭と入れ子。終わったものと開いているもの）を、始めた順に返す。"""
        index = self.span_index(run_id)
        if span_id not in index["by_id"]:
            raise UnknownRunError(span_id)
        return subtree(span_id, index["by_id"], index["children"])

    def span_index(self, run_id: str) -> dict[str, Any]:
        """実行のスパンの索引（ID ごと・子ごと）。spans.jsonl・live.json が変わったら作り直す。"""
        run_dir = self.run_dir(run_id)
        marks = tuple(file_mark(run_dir / name) for name in ("spans.jsonl", "live.json"))
        cached = self.unit_cache.get(run_id)
        if cached and cached[0] == marks:
            return cached[1]
        finished = self.spans(run_id)[0]
        live = read_json(run_dir / "live.json") or {}
        by_id: dict[str, dict[str, Any]] = {
            span["span_id"]: span for span in live.get("open_spans", [])
        }
        by_id.update({span["span_id"]: span for span in finished})  # 終わったほうを使う
        children: dict[str, list[str]] = {}
        for span in by_id.values():
            parent_id = span.get("parent_span_id")
            if parent_id and parent_id in by_id:
                children.setdefault(parent_id, []).append(span["span_id"])
        index = {"by_id": by_id, "children": children, "units": {}}
        self.unit_cache[run_id] = (marks, index)
        return index

    def signature(self, run_id: str) -> dict[str, tuple[int, int]]:
        """ファイルが変わったかを見分ける印（更新時刻と大きさ）。"""
        run_dir = self.run_dir(run_id)
        marks = {}
        for name in (*STATE_FILES, "spans.jsonl"):
            path = run_dir / name
            stat = path.stat() if path.exists() else None
            marks[name] = (stat.st_mtime_ns, stat.st_size) if stat else (0, 0)
        return marks


def subtree(
    root_id: str, by_id: dict[str, dict[str, Any]], children: dict[str, list[str]]
) -> list[dict[str, Any]]:
    """頭と、その入れ子のスパン（始めた順）。

    始めた時刻が同じなら、木の浅い方（親）を先にする。時計の細かさの中で親と子が同時に始まると、
    乱数の span_id で順が決まり、頭が先頭に来なくなるため（#411）。
    """
    found: list[tuple[dict[str, Any], int]] = []
    stack = [(root_id, 0)]
    while stack:
        span_id, depth = stack.pop()
        found.append((by_id[span_id], depth))
        stack.extend((child_id, depth + 1) for child_id in children.get(span_id, []))
    ordered = sorted(found, key=lambda item: (item[0]["start_time"], item[1], item[0]["span_id"]))
    return [span for span, _depth in ordered]


def is_unit_root(
    span: dict[str, Any], parent: dict[str, Any] | None, unit_graphs: frozenset[str]
) -> bool:
    attributes = span.get("attributes", {})
    if attributes.get(semconv.KIND) != semconv.KIND_GRAPH:
        return False
    if semconv.TRACE_UNIT in attributes:
        return True
    return (
        parent is not None
        and parent.get("attributes", {}).get(semconv.NODE_KIND) == "subgraph"
        and attributes.get(semconv.GRAPH) in unit_graphs
    )


def unit_summary(run_id: str, root: dict[str, Any], spans: list[dict[str, Any]]) -> dict[str, Any]:
    context: dict[str, Any] = {}
    for span in spans:  # 頭が先（始めた順）
        for key, value in span.get("attributes", {}).items():
            if not key.startswith(semconv.CONTEXT_PREFIX):
                continue
            name = key.removeprefix(semconv.CONTEXT_PREFIX)
            if name not in context:
                context[name] = value
            elif isinstance(value, int | float) and isinstance(context[name], int | float):
                context[name] = max(context[name], value)
    roles = sorted(
        {
            str(span["attributes"][semconv.AGENT_NAME])
            for span in spans
            if span.get("attributes", {}).get(semconv.KIND) == semconv.KIND_AGENT
            and semconv.AGENT_NAME in span["attributes"]
        }
    )
    attributes = root.get("attributes", {})
    return {
        "run_id": run_id,
        "trace_id": root["trace_id"],
        "span_id": root["span_id"],
        "graph": str(attributes.get(semconv.GRAPH, "")),
        "name": root["name"],
        "start_time": root["start_time"],
        "end_time": root.get("end_time"),
        "status": root.get("status"),
        "running": root.get("end_time") is None,
        "outcome": attributes.get(semconv.OUTCOME),
        "context": context,
        "roles": roles,
        "span_count": len(spans),
    }


def find_units(
    run_id: str,
    by_id: dict[str, dict[str, Any]],
    children: dict[str, list[str]],
    unit_graphs: frozenset[str],
) -> list[dict[str, Any]]:
    units = []
    for span in by_id.values():
        parent_id = span.get("parent_span_id")
        if is_unit_root(span, by_id.get(parent_id) if parent_id else None, unit_graphs):
            units.append(unit_summary(run_id, span, subtree(span["span_id"], by_id, children)))
    return sorted(units, key=lambda unit: (unit["start_time"], unit["span_id"]))


def file_mark(path: Path) -> tuple[int, int]:
    """ファイルが変わったかを見分ける印（更新時刻と大きさ。なければ 0）。"""
    if not path.exists():
        return (0, 0)
    stat = path.stat()
    return (stat.st_mtime_ns, stat.st_size)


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
