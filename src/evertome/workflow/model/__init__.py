"""グラフの模型：ノード、エッジ、役、登録簿、結果。実行の仕組みには依存しない。"""

from evertome.workflow.model.graph import (
    ANY_OUTCOME,
    Condition,
    Context,
    Edge,
    Graph,
    Node,
    NoMatchingEdgeError,
    select_edge,
)
from evertome.workflow.model.registry import Registry
from evertome.workflow.model.results import NodeContext, NodeResult, as_node_result
from evertome.workflow.model.roles import Role
from evertome.workflow.model.validation import GraphDefinitionError, validate, validate_all

__all__ = [
    "ANY_OUTCOME",
    "Condition",
    "Context",
    "Edge",
    "Graph",
    "GraphDefinitionError",
    "Node",
    "NoMatchingEdgeError",
    "NodeContext",
    "NodeResult",
    "Registry",
    "Role",
    "as_node_result",
    "select_edge",
    "validate",
    "validate_all",
]
