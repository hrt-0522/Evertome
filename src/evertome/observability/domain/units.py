"""仕事の単位（章の 1 試行など）の切り方（#348・#349。#503 でエンジンの読み手から移した）。

単位の頭は、graphloop.trace.unit の付いたグラフのスパン。それがない前の記録（#348 より前）
では、決まったグラフに子グラフとして入ったスパン（親が subgraph のノード）を頭にする。
"""

from typing import Any

from evertome.contracts import telemetry as semconv


def span_index(
    finished: list[dict[str, Any]], open_spans: list[dict[str, Any]]
) -> tuple[dict[str, dict[str, Any]], dict[str, list[str]]]:
    """スパンの索引（ID ごと・子ごと）。同じスパンが両方にあれば、終わったほうを使う。"""
    by_id: dict[str, dict[str, Any]] = {span["span_id"]: span for span in open_spans}
    by_id.update({span["span_id"]: span for span in finished})
    children: dict[str, list[str]] = {}
    for span in by_id.values():
        parent_id = span.get("parent_span_id")
        if parent_id and parent_id in by_id:
            children.setdefault(parent_id, []).append(span["span_id"])
    return by_id, children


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
