"""本 1 冊のトレース（#349）：仕事の単位（章の 1 試行・修正項目の 1 試行）の一覧と、単位 1 つ。

単位は実行のスパンの記録から観測の基盤が切り出し、entrypoints が口（RunTraceSource）で渡す。ここでは
それを本の言葉（章・試行・周・結果）にし、章の試行には周ごとの判定（write/rounds/）を添える。
読むだけで、書き換えない。
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from evertome.generation.application.chapters import rounds_json
from evertome.generation.application.phases.revise.graphs import REVISION
from evertome.generation.application.phases.write.graphs import CHAPTER
from evertome.generation.application.services import BookServices

# 仕事の単位のグラフ（own_trace）。前の記録（#348 より前）を試行に分けるのにも使う
UNIT_GRAPHS = frozenset(graph.name for graph in (CHAPTER, REVISION) if graph.own_trace)

TraceResult = Literal["passed", "failed", "running", "stopped", "error"]


@dataclass(frozen=True)
class TraceFilter:
    unit: str | None = None
    chapter_id: str | None = None
    role: str | None = None
    result: TraceResult | None = None
    since: str | None = None  # 始めた日（YYYY-MM-DD）がこの日より前のものは除く
    until: str | None = None  # 始めた日がこの日より後のものは除く


class RunTraceSource(Protocol):
    """本 1 冊の実行の一覧と、実行の中の仕事の単位（観測の基盤が切り出す。#503）。"""

    def list_runs(self) -> list[dict[str, Any]]: ...

    def trace_units(self, run_id: str, unit_graphs: frozenset[str]) -> list[dict[str, Any]]: ...

    def unit_spans(self, run_id: str, span_id: str) -> list[dict[str, Any]]:
        """ない単位は LookupError。"""
        ...


@dataclass(frozen=True)
class BookRuns:
    """本 1 冊の実行の読み手（索引は読み手が実行ごとに持ち、ファイルが変わるまで使い回す）。"""

    book_id: str
    book_name: str
    reader: RunTraceSource


def as_int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def result_of(unit: dict[str, Any]) -> TraceResult:
    if unit["running"]:
        return "running"
    if unit["status"] == "error":
        return "error"
    if unit["status"] == "interrupted":
        return "stopped"
    return "passed" if unit["outcome"] == "passed" else "failed"


def label_of(graph: str, subject: str | None, attempt: int | None) -> str:
    if subject is None:
        return f"{graph} の試行"
    return f"{subject} の試行 {attempt}" if attempt is not None else f"{subject} の試行"


def trace_item(unit: dict[str, Any], source: BookRuns) -> dict[str, Any]:
    context = unit["context"]
    chapter_id = context.get("chapter_id")
    revision_id = context.get("revision_id")
    attempt = as_int(context.get("attempt"))
    subject = revision_id if unit["graph"] == REVISION.name else chapter_id
    return {
        "id": unit["span_id"],
        "book_id": source.book_id,
        "book_name": source.book_name,
        "run_id": unit["run_id"],
        "trace_id": unit["trace_id"],
        "unit": unit["graph"],
        "label": label_of(unit["graph"], str(subject) if subject else None, attempt),
        "chapter_id": str(chapter_id) if chapter_id else None,
        "revision_id": str(revision_id) if revision_id else None,
        "attempt": attempt,
        "rounds": as_int(context.get("round")),
        "result": result_of(unit),
        "roles": unit["roles"],
        "start_time": unit["start_time"],
        "end_time": unit["end_time"],
        "span_count": unit["span_count"],
    }


def matches(item: dict[str, Any], query: TraceFilter) -> bool:
    day = item["start_time"][:10]
    return (
        (query.unit is None or item["unit"] == query.unit)
        and (query.chapter_id is None or item["chapter_id"] == query.chapter_id)
        and (query.role is None or query.role in item["roles"])
        and (query.result is None or item["result"] == query.result)
        and (query.since is None or day >= query.since)
        and (query.until is None or day <= query.until)
    )


def all_items(source: BookRuns) -> list[dict[str, Any]]:
    """本の実行すべての単位（新しく始めた順）。"""
    reader = source.reader
    items = [
        trace_item(unit, source)
        for run in reader.list_runs()
        for unit in reader.trace_units(run["run_id"], UNIT_GRAPHS)
    ]
    return sorted(items, key=sort_key, reverse=True)


def sort_key(item: dict[str, Any]) -> str:
    """並びと区切りの鍵（始めた時刻。同じなら本と単位の ID で決める）。"""
    return f"{item['start_time']}|{item['book_id']}|{item['id']}"


def trace_list(source: BookRuns, query: TraceFilter) -> list[dict[str, Any]]:
    return [item for item in all_items(source) if matches(item, query)]


def library_trace_list(sources: Iterable[BookRuns], query: TraceFilter) -> list[dict[str, Any]]:
    """全部の本の単位（新しく始めた順。#380）。本ごとの読み手の索引を使い回す。"""
    items = [item for source in sources for item in trace_list(source, query)]
    return sorted(items, key=sort_key, reverse=True)


def trace_detail(services: BookServices, source: BookRuns, unit_id: str) -> dict[str, Any] | None:
    """単位 1 つ：要約・スパン（頭と入れ子）・章の試行なら周ごとの判定。ない単位は None。"""
    item = next((item for item in all_items(source) if item["id"] == unit_id), None)
    if item is None:
        return None
    try:
        spans = source.reader.unit_spans(item["run_id"], unit_id)
    except LookupError:
        return None
    rounds = []
    if item["unit"] == CHAPTER.name and item["chapter_id"] and item["attempt"] is not None:
        rounds = [
            entry
            for entry in rounds_json(services, item["chapter_id"])
            if entry["attempt"] == item["attempt"]
        ]
    return {"trace": item, "spans": spans, "rounds": rounds}
