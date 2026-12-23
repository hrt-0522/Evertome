"""計画のグラフ。

要件書を読む → 構成を決める → 部ごとに細分化する → 機械の検査 → 計画レビュー
  → 通れば設計書を確定する
  → 誤りがあれば、構成の誤りは構成から、部の誤りはその部だけやり直す
  → 周の上限まで直らなければ、残った指摘を記録して確定する（止めない）
"""

from evertome.workflow import Edge, Graph, Node

AGENT_OUTCOMES = ("done", "error", "violated")


PLAN = Graph(
    name="plan",
    version="1",
    entry="load_requirements",
    label="計画",
    nodes=(
        Node(
            "load_requirements",
            "function",
            ("ready", "parts", "missing"),
            function="load_requirements",
            label="要件書を読む",
        ),
        Node("outline", "agent", AGENT_OUTCOMES, role="planner_outline", label="構成を決める"),
        Node(
            "pick_part", "function", ("found", "none_left"), function="pick_part", label="部を選ぶ"
        ),
        Node("detail", "agent", AGENT_OUTCOMES, role="planner_detail", label="部を細分化する"),
        Node(
            "validate_design",
            "function",
            ("valid", "invalid"),
            function="validate_design",
            label="機械の検査",
        ),
        Node(
            "review",
            "agent",
            ("passed", "failed", "error", "violated"),
            role="plan_reviewer",
            label="計画レビュー",
        ),
        Node(
            "route",
            "function",
            ("passed", "revise_outline", "revise_parts", "exhausted"),
            function="route",
            label="直す場所を決める",
        ),
        Node(
            "freeze_design",
            "function",
            ("frozen", "held"),
            function="freeze_design",
            label="設計書を確定する",
        ),
        Node(
            "outline_error",
            "function",
            ("retry", "give_up"),
            function="outline_error",
            label="試し直す",
        ),
        Node(
            "detail_error",
            "function",
            ("retry", "give_up"),
            function="detail_error",
            label="試し直す",
        ),
        Node(
            "review_error",
            "function",
            ("retry", "give_up"),
            function="review_error",
            label="試し直す",
        ),
        Node("set_aside", "end", label="再計画を保留"),
        Node("planned", "end", label="設計書ができた"),
        Node("no_requirements", "end", label="要件書がない"),
        Node("failed", "end", label="エラーが続いた"),
    ),
    edges=(
        Edge("load_requirements", "ready", "outline"),
        Edge("load_requirements", "parts", "pick_part"),
        Edge("load_requirements", "missing", "no_requirements"),
        Edge("outline", "done", "pick_part"),
        Edge("outline", "*", "outline_error"),
        Edge("outline_error", "retry", "outline"),
        Edge("outline_error", "give_up", "failed"),
        Edge("pick_part", "found", "detail"),
        Edge("pick_part", "none_left", "validate_design"),
        Edge("detail", "done", "pick_part"),
        Edge("detail", "*", "detail_error"),
        Edge("detail_error", "retry", "detail"),
        Edge("detail_error", "give_up", "failed"),
        Edge("validate_design", "valid", "review"),
        Edge("validate_design", "invalid", "route", label="機械の指摘"),
        Edge("review", "passed", "route"),
        Edge("review", "failed", "route", label="レビューの指摘"),
        Edge("review", "*", "review_error"),
        Edge("review_error", "retry", "review"),
        Edge("review_error", "give_up", "failed"),
        Edge("route", "passed", "freeze_design"),
        Edge("route", "exhausted", "freeze_design", label="指摘を記録して確定"),
        Edge("route", "revise_outline", "outline", label="構成から直す"),
        Edge("route", "revise_parts", "pick_part", label="部だけ直す"),
        Edge("freeze_design", "held", "set_aside"),
        Edge("freeze_design", "frozen", "planned"),
    ),
)
