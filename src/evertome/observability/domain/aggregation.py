"""スパンの記録から集計する（メトリクスは別に記録しない。#503 でエンジンから移した）。"""

from collections import defaultdict
from datetime import datetime
from typing import Any

from evertome.contracts import telemetry as semconv

TOKEN_KEYS = (
    semconv.INPUT_TOKENS,
    semconv.OUTPUT_TOKENS,
    semconv.CACHE_READ_TOKENS,
    semconv.CACHE_CREATION_TOKENS,
)


def seconds_between(start: str, end: str | None) -> float:
    if not end:
        return 0.0
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()


def empty_bucket() -> dict[str, Any]:
    return {
        "count": 0,
        "seconds": 0.0,
        "cost_usd": 0.0,
        "errors": 0,
        **{key: 0 for key in TOKEN_KEYS},
    }


def add_to_bucket(bucket: dict[str, Any], span: dict[str, Any]) -> None:
    attributes = span["attributes"]
    bucket["count"] += 1
    bucket["seconds"] += seconds_between(span["start_time"], span["end_time"])
    bucket["cost_usd"] += float(attributes.get(semconv.COST_USD) or 0)
    bucket["errors"] += span["status"] in ("error", "denied")
    for key in TOKEN_KEYS:
        bucket[key] += int(attributes.get(key) or 0)


def summarize_run_totals(spans: list[dict[str, Any]]) -> dict[str, Any]:
    """実行の一覧に出す合計。トークンと額はエージェントのスパンだけを数える。"""
    totals = empty_bucket()
    for span in spans:
        if span["attributes"].get(semconv.KIND) == semconv.KIND_AGENT:
            add_to_bucket(totals, span)
    totals["wait_seconds"] = sum(
        seconds_between(span["start_time"], span["end_time"])
        for span in spans
        if span["attributes"].get(semconv.KIND) == semconv.KIND_WAIT
    )
    return totals


def aggregate(spans: list[dict[str, Any]]) -> dict[str, Any]:
    by_role: dict[str, dict[str, Any]] = defaultdict(empty_bucket)
    by_node: dict[str, dict[str, Any]] = defaultdict(empty_bucket)
    by_context: dict[str, dict[str, dict[str, Any]]] = defaultdict(
        lambda: defaultdict(empty_bucket)
    )
    tools: dict[str, dict[str, Any]] = defaultdict(empty_bucket)
    waits: dict[str, float] = defaultdict(float)
    outcomes: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    skills: dict[str, dict[str, set[str]]] = defaultdict(
        lambda: {"configured": set(), "loaded": set(), "used": set()}
    )

    for span in spans:
        attributes = span["attributes"]
        kind = attributes.get(semconv.KIND)
        if kind == semconv.KIND_AGENT:
            role = attributes.get(semconv.AGENT_NAME, "?")
            add_to_bucket(by_role[role], span)
            for key, value in attributes.items():
                if key.startswith(semconv.CONTEXT_PREFIX):
                    name = key.removeprefix(semconv.CONTEXT_PREFIX)
                    add_to_bucket(by_context[name][str(value)], span)
            for field, attribute in (
                ("configured", semconv.SKILLS_CONFIGURED),
                ("loaded", semconv.SKILLS_LOADED),
                ("used", semconv.SKILLS_USED),
            ):
                skills[role][field].update(attributes.get(attribute) or [])
        if kind in (semconv.KIND_AGENT, semconv.KIND_NODE) and semconv.NODE in attributes:
            node_key = f"{attributes.get(semconv.GRAPH)}:{attributes[semconv.NODE]}"
            add_to_bucket(by_node[node_key], span)
            if outcome := attributes.get(semconv.OUTCOME):
                outcomes[node_key][outcome] += 1
        elif kind == semconv.KIND_TOOL:
            add_to_bucket(tools[attributes.get(semconv.TOOL_NAME, "?")], span)
        elif kind == semconv.KIND_WAIT:
            limit_type = attributes.get(semconv.WAIT_LIMIT_TYPE, "unknown")
            waits[limit_type] += seconds_between(span["start_time"], span["end_time"])

    return {
        "totals": summarize_run_totals(spans),
        "by_role": dict(by_role),
        "by_node": dict(by_node),
        "by_context": {key: dict(values) for key, values in by_context.items()},
        "tools": dict(tools),
        "waits": dict(waits),
        "outcomes": {key: dict(values) for key, values in outcomes.items()},
        "skills": {
            role: {field: sorted(values) for field, values in fields.items()}
            for role, fields in skills.items()
        },
    }
