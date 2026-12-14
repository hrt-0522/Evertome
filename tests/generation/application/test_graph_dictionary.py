"""英語の画面がグラフ・ノード・矢印の名前を訳せるか（#440）。

名前の日本語はグラフの定義（application/phases/*/graphs.py）が持ち、API はそのまま返す。
英語は画面の辞書 clients/web/src/i18n/locales/graphs.en.json が ID で引く。グラフを足したり
ノードの名前を変えたりしたら、辞書にも足す。
"""

import json
from pathlib import Path

import pytest

from evertome.generation.application.app import FINISH_GRAPHS, PLAN, REVISE_GRAPHS, WRITE_GRAPHS

DICTIONARY = Path(__file__).parents[3] / "clients/web/src/i18n/locales/graphs.en.json"
GRAPHS = (PLAN, *WRITE_GRAPHS, *FINISH_GRAPHS, *REVISE_GRAPHS)


@pytest.fixture(scope="module")
def english() -> dict:
    return json.loads(DICTIONARY.read_text(encoding="utf-8"))


@pytest.mark.parametrize("graph", GRAPHS, ids=lambda graph: graph.name)
def test_every_label_of_the_graph_has_english(graph, english):
    entry = english.get(graph.name)
    assert entry, f"{graph.name} が辞書にない"
    assert entry["label"]
    missing_nodes = [
        node.id for node in graph.nodes if node.label and node.id not in entry["nodes"]
    ]
    assert not missing_nodes, f"{graph.name} のノードの英語がない：{missing_nodes}"
    missing_edges = [
        f"{edge.source}:{edge.on}"
        for edge in graph.edges
        if edge.label and f"{edge.source}:{edge.on}" not in entry["edges"]
    ]
    assert not missing_edges, f"{graph.name} の矢印の英語がない：{missing_edges}"


def test_dictionary_has_no_unknown_graphs(english):
    assert set(english) == {graph.name for graph in GRAPHS}
