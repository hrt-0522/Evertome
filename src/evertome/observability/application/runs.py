"""実行 1 つの記録を読んで答える：合計・集計・仕事の単位・スパン・生ログ（#503）。

合計と仕事の単位の索引は、記録が変わったときだけ作り直す（画面は数秒ごとに読みに来る。#205）。
"""

from typing import Any

from evertome.observability.domain.aggregation import aggregate, summarize_run_totals
from evertome.observability.domain.ports import RunTotalsQuery, SpanStore, UnknownRecordError
from evertome.observability.domain.units import find_units, span_index, subtree


class RunTelemetry:
    def __init__(self, store: SpanStore, totals_query: RunTotalsQuery | None = None) -> None:
        self.store = store
        self.totals_query = totals_query
        self.all_totals_cache: tuple[dict[str, int], dict[str, dict[str, Any]]] | None = None
        self.totals_cache: dict[str, tuple[int, dict[str, Any]]] = {}
        self.index_cache: dict[str, tuple[Any, dict[str, Any]]] = {}

    def totals(self, run_id: str) -> dict[str, Any]:
        """実行の一覧に出す合計。記録が伸びたときだけ計算し直す。"""
        size = self.store.finished_size(run_id)
        cached = self.totals_cache.get(run_id)
        if cached and cached[0] == size:
            return cached[1]
        totals = summarize_run_totals(self.store.finished_spans(run_id) if size else [])
        self.totals_cache[run_id] = (size, totals)
        return totals

    def totals_by_run(self, run_ids: list[str]) -> dict[str, dict[str, Any]]:
        """実行ごとの合計（実行の一覧に出す）。記録のどれかが変わったときだけ数え直す。

        問い合わせ（DuckDB）があれば全部の実行を 1 度に数え、なければ 1 つずつ数える。
        """
        if self.totals_query is None:
            return {run_id: self.totals(run_id) for run_id in run_ids}
        sizes = self.store.finished_sizes()
        if self.all_totals_cache is None or self.all_totals_cache[0] != sizes:
            self.all_totals_cache = (sizes, self.totals_query.run_totals())
        counted = self.all_totals_cache[1]
        return {run_id: counted.get(run_id) or summarize_run_totals([]) for run_id in run_ids}

    def metrics(self, run_id: str) -> dict[str, Any]:
        """役・ノード・文脈・道具・待ちごとの集計。"""
        return aggregate(self.store.finished_spans(run_id))

    def span_page(
        self, run_id: str, offset: int, limit: int | None
    ) -> tuple[list[dict[str, Any]], int, bool]:
        return self.store.span_page(run_id, offset, limit)

    def session_log(self, run_id: str, log_name: str, tail: int = 300) -> list[Any]:
        return self.store.session_log(run_id, log_name, tail)

    def trace_units(self, run_id: str, unit_graphs: frozenset[str]) -> list[dict[str, Any]]:
        """実行の中の仕事の単位（章の 1 試行など）の要約を、始めた順に返す。

        文脈（graphloop.context.*）は頭と入れ子から集め、数はいちばん大きい値、ほかは最初の値にする。
        """
        index = self.index(run_id)
        units = index["units"].get(unit_graphs)
        if units is None:
            units = find_units(run_id, index["by_id"], index["children"], unit_graphs)
            index["units"][unit_graphs] = units
        return units

    def unit_spans(self, run_id: str, span_id: str) -> list[dict[str, Any]]:
        """単位 1 つのスパン（頭と入れ子。終わったものと開いているもの）を、始めた順に返す。"""
        index = self.index(run_id)
        if span_id not in index["by_id"]:
            raise UnknownRecordError(span_id)
        return subtree(span_id, index["by_id"], index["children"])

    def index(self, run_id: str) -> dict[str, Any]:
        mark = self.store.change_mark(run_id)
        cached = self.index_cache.get(run_id)
        if cached and cached[0] == mark:
            return cached[1]
        by_id, children = span_index(
            self.store.finished_spans(run_id), self.store.open_spans(run_id)
        )
        index = {"by_id": by_id, "children": children, "units": {}}
        self.index_cache[run_id] = (mark, index)
        return index
