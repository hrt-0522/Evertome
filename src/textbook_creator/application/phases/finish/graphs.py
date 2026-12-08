"""仕上げのグラフ（ループは置かない。docs/design/overview.md）。

仕上げを始める → 次の部 → 一貫性レビュー →（図があれば）図のレビュー → 次の部 …
→ 全体を照らすレビュー → 指摘をまとめる →（直す指摘があれば）仕上げエージェント
→ 機械の検査 → 報告を作る（人には返さず終わる。ここから修正のフェーズ）
レビューのセッションのエラーが続いたら、見られなかったことを残して先へ進む。
"""

from textbook_creator.workflow import Edge, Graph, Node

AGENT_OUTCOMES = ("done", "error", "violated")


VERSION = "3"  # 2：仕上げエージェントを束ごとに動かす。3：人に返さず終わる


RETRY = ("retry", "give_up")


FINISH = Graph(
    name="finish",
    version=VERSION,
    entry="load_finish",
    label="仕上げ",
    nodes=(
        Node(
            "load_finish",
            "function",
            ("ready", "missing"),
            function="load_finish",
            label="仕上げを始める",
        ),
        Node(
            "pick_group", "function", ("found", "none_left"), function="pick_group", label="次の部"
        ),
        Node(
            "part_reviewer",
            "agent",
            AGENT_OUTCOMES,
            role="part_reviewer",
            label="一貫性レビュー（部）",
        ),
        Node("part_error", "function", RETRY, function="part_review_error", label="試し直す"),
        Node(
            "part_give_up",
            "function",
            ("set",),
            function="give_up_part_review",
            label="できなかった",
        ),
        Node("has_figures", "function", ("yes", "no"), function="has_figures", label="図があるか"),
        Node(
            "figure_reviewer",
            "agent",
            AGENT_OUTCOMES,
            role="figure_reviewer",
            label="図のレビュー（部）",
        ),
        Node("figure_error", "function", RETRY, function="figure_review_error", label="試し直す"),
        Node(
            "figure_give_up",
            "function",
            ("set",),
            function="give_up_figure_review",
            label="できなかった",
        ),
        Node("next_group", "function", ("ready",), function="next_group", label="次へ"),
        Node(
            "cross_reviewer",
            "agent",
            AGENT_OUTCOMES,
            role="cross_reviewer",
            label="全体を照らすレビュー",
        ),
        Node("cross_error", "function", RETRY, function="cross_review_error", label="試し直す"),
        Node(
            "cross_give_up",
            "function",
            ("set",),
            function="give_up_cross_review",
            label="できなかった",
        ),
        Node(
            "merge_findings",
            "function",
            ("has_fixes", "no_fixes"),
            function="merge_findings",
            label="指摘をまとめる",
        ),
        Node(
            "pick_batch",
            "function",
            ("found", "none_left"),
            function="pick_batch",
            label="次の束",
        ),
        Node("finisher", "agent", AGENT_OUTCOMES, role="finisher", label="仕上げエージェント"),
        Node("finisher_error", "function", RETRY, function="finisher_error", label="試し直す"),
        Node("skip_batch", "function", ("set",), function="skip_batch", label="束を飛ばす"),
        Node("finish_checks", "function", ("ready",), function="finish_checks", label="機械の検査"),
        Node("write_report", "function", ("ready",), function="write_report", label="報告を作る"),
        Node("finished", "end", label="仕上げた（修正のフェーズへ）"),
        Node("not_ready", "end", label="まだ仕上げられない"),
    ),
    edges=(
        Edge("load_finish", "ready", "pick_group"),
        Edge("load_finish", "missing", "not_ready"),
        Edge("pick_group", "found", "part_reviewer"),
        Edge("pick_group", "none_left", "cross_reviewer"),
        Edge("part_reviewer", "done", "has_figures"),
        Edge("part_reviewer", "violated", "part_give_up"),
        Edge("part_reviewer", "error", "part_error"),
        Edge("part_error", "retry", "part_reviewer"),
        Edge("part_error", "give_up", "part_give_up"),
        Edge("part_give_up", "set", "has_figures"),
        Edge("has_figures", "yes", "figure_reviewer"),
        Edge("has_figures", "no", "next_group"),
        Edge("figure_reviewer", "done", "next_group"),
        Edge("figure_reviewer", "violated", "figure_give_up"),
        Edge("figure_reviewer", "error", "figure_error"),
        Edge("figure_error", "retry", "figure_reviewer"),
        Edge("figure_error", "give_up", "figure_give_up"),
        Edge("figure_give_up", "set", "next_group"),
        Edge("next_group", "ready", "pick_group"),
        Edge("cross_reviewer", "done", "merge_findings"),
        Edge("cross_reviewer", "violated", "cross_give_up"),
        Edge("cross_reviewer", "error", "cross_error"),
        Edge("cross_error", "retry", "cross_reviewer"),
        Edge("cross_error", "give_up", "cross_give_up"),
        Edge("cross_give_up", "set", "merge_findings"),
        Edge("merge_findings", "has_fixes", "pick_batch"),
        Edge("merge_findings", "no_fixes", "finish_checks"),
        Edge("pick_batch", "found", "finisher"),
        Edge("pick_batch", "none_left", "finish_checks"),
        Edge("finisher", "done", "pick_batch"),
        Edge("finisher", "violated", "skip_batch"),
        Edge("finisher", "error", "finisher_error"),
        Edge("finisher_error", "retry", "finisher"),
        Edge("finisher_error", "give_up", "skip_batch"),
        Edge("skip_batch", "set", "pick_batch"),
        Edge("finish_checks", "ready", "write_report"),
        Edge("write_report", "ready", "finished"),
    ),
)


GRAPHS = (FINISH,)
