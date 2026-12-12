"""グラフの型（ノード、エッジ、グラフ）と、エッジの選び方。

ノードは実行すると「結果の札」（outcome）を 1 つ返し、実行器はその札と条件で
次のエッジを選ぶ。関数・条件・役・子グラフは名前で参照し、実体は Registry に置く。
名前で持つのは、定義をそのまま JSON にしてダッシュボードで見せるため。
"""

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from typing import Any, Literal

Context = dict[str, Any]
Condition = Callable[[Context], bool]
NodeKind = Literal["agent", "function", "subgraph", "end"]
ANY_OUTCOME = "*"


@dataclass(frozen=True)
class Edge:
    source: str  # どのノードから
    on: str  # どの結果の札のとき（"*" ならどの札でも）
    target: str  # どこへ
    when: str | None = None  # 条件の名前（なければ常に真）
    label: str = ""  # 図とトレースに出す説明

    @property
    def name(self) -> str:
        """トレースに記録するときの名前（例：gate→prepare_round）。"""
        return f"{self.source}→{self.target}"


@dataclass(frozen=True)
class Node:
    id: str
    kind: NodeKind
    outcomes: tuple[str, ...] = ()  # 返しうる結果の札（end は空）
    label: str = ""
    role: str | None = None  # agent：役の名前
    function: str | None = None  # function：登録した関数の名前
    subgraph: str | None = None  # subgraph：子グラフの名前
    # subgraph：子グラフが終わったとき、親の文脈へ書き戻すキー
    exports: tuple[str, ...] = ()


@dataclass(frozen=True)
class Graph:
    name: str
    version: str
    entry: str
    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]
    label: str = ""
    # 仕事の単位：子グラフとして入るたびに新しいトレースを始め、呼んだノードとリンクでつなぐ（#348）
    own_trace: bool = False

    def node(self, node_id: str) -> Node:
        for node in self.nodes:
            if node.id == node_id:
                return node
        raise KeyError(f"{self.name} にノード {node_id} がありません")

    def edges_from(self, node_id: str) -> list[Edge]:
        """そのノードから出るエッジを、定義した順に返す。"""
        return [edge for edge in self.edges if edge.source == node_id]

    def to_json(self) -> dict[str, Any]:
        """graph.json に書く形。ダッシュボードはこれを読んで図を描く。"""
        return asdict(self)


class NoMatchingEdgeError(LookupError):
    """どのエッジにも当てはまらない（定義の誤り）。"""


def select_edge(
    graph: Graph,
    node_id: str,
    outcome: str,
    context: Context,
    conditions: Mapping[str, Condition],
) -> Edge:
    """結果の札と条件で、次に通るエッジを選ぶ。定義した順で最初に当てはまる 1 本。"""
    for edge in graph.edges_from(node_id):
        if edge.on not in (outcome, ANY_OUTCOME):
            continue
        if edge.when is not None and not conditions[edge.when](context):
            continue
        return edge
    raise NoMatchingEdgeError(
        f"{graph.name} のノード {node_id} から、札 {outcome} で通れるエッジがありません"
    )
