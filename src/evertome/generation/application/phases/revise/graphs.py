"""修正フェーズのグラフ。

revise（修正）：修正項目を読む → 振り分け（読者と仕上げの候補を、振り分け役が束ごとに見る）
  → 次の項目 → 項目の試行（子グラフ）
  → 直した・直らなかったを記録 → 次の項目 …
  章を書き直す項目（kind が rewrite）は、項目の試行の代わりに、実行フェーズの章の試行（chapter）を
  その章だけ動かす（執筆 → 2 つの検査 → 関門）。本全体の仕上げはやり直さない（#41）
  採用した項目がなくなったら終わる。試行の上限まで直らない項目は要確認にして、ほかを進める
revision（項目の試行）：周を始める → 直す → 差分と書き出し → 内容の検査 → 出典の検査 → 関門
  → 不合格で周が残っていれば、周を始めるに戻る（実行フェーズの章の試行と同じ形）
"""

from evertome.workflow import Edge, Graph, Node

AGENT_OUTCOMES = ("done", "error", "violated")


VERSION = "3"  # 2：振り分け役を入れた（2026-11-11）。3：章を書き直す項目（2026-11-18）


REVISION = Graph(
    name="revision",
    version=VERSION,
    entry="prepare_round",
    label="項目の試行",
    own_trace=True,  # 修正項目の 1 試行を 1 つのトレースにする（#348）
    nodes=(
        Node(
            "prepare_round",
            "function",
            ("ready",),
            function="prepare_revision_round",
            label="周を始める",
        ),
        Node("fixer", "agent", AGENT_OUTCOMES, role="fixer", label="直す"),
        Node(
            "prepare_review",
            "function",
            ("ready",),
            function="prepare_revision_review",
            label="差分と書き出し",
        ),
        Node(
            "content_reviewer",
            "agent",
            AGENT_OUTCOMES,
            role="revision_content_reviewer",
            label="内容の検査",
        ),
        Node(
            "citation_reviewer",
            "agent",
            AGENT_OUTCOMES,
            role="revision_citation_reviewer",
            label="出典の検査",
        ),
        Node("gate", "function", ("passed", "failed"), function="revision_gate", label="関門"),
        Node(
            "mark_invalid",
            "function",
            ("set",),
            function="revision_mark_invalid",
            label="無効にする",
        ),
        Node(
            "fixer_error",
            "function",
            ("retry", "give_up"),
            function="fixer_error",
            label="試し直す",
        ),
        Node(
            "content_error",
            "function",
            ("retry", "give_up"),
            function="revision_content_error",
            label="試し直す",
        ),
        Node(
            "citation_error",
            "function",
            ("retry", "give_up"),
            function="revision_citation_error",
            label="試し直す",
        ),
        Node("passed", "end", label="直った"),
        Node("failed", "end", label="直らなかった"),
    ),
    edges=(
        Edge("prepare_round", "ready", "fixer"),
        Edge("fixer", "done", "prepare_review"),
        Edge("fixer", "violated", "mark_invalid"),
        Edge("fixer", "error", "fixer_error"),
        Edge("fixer_error", "retry", "fixer"),
        Edge("fixer_error", "give_up", "failed"),
        Edge("prepare_review", "ready", "content_reviewer"),
        Edge("content_reviewer", "done", "citation_reviewer"),
        Edge("content_reviewer", "violated", "mark_invalid"),
        Edge("content_reviewer", "error", "content_error"),
        Edge("content_error", "retry", "content_reviewer"),
        Edge("content_error", "give_up", "failed"),
        Edge("citation_reviewer", "done", "gate"),
        Edge("citation_reviewer", "violated", "mark_invalid"),
        Edge("citation_reviewer", "error", "citation_error"),
        Edge("citation_error", "retry", "citation_reviewer"),
        Edge("citation_error", "give_up", "failed"),
        Edge("gate", "passed", "passed"),
        Edge("gate", "failed", "prepare_round", when="rounds_left", label="次の周"),
        Edge("gate", "failed", "failed"),
        Edge("mark_invalid", "set", "failed"),
    ),
)


REVISE = Graph(
    name="revise",
    version=VERSION,
    entry="load_revisions",
    label="修正",
    nodes=(
        Node(
            "load_revisions",
            "function",
            ("ready", "missing"),
            function="load_revisions",
            label="修正項目を読む",
        ),
        Node(
            "pick_judge_batch",
            "function",
            ("found", "none_left"),
            function="pick_judge_batch",
            label="振り分ける束",
        ),
        Node("judge", "agent", AGENT_OUTCOMES, role="revision_judge", label="振り分け"),
        Node(
            "judge_error",
            "function",
            ("retry", "give_up"),
            function="judge_error",
            label="試し直す",
        ),
        Node(
            "skip_judging",
            "function",
            ("skipped",),
            function="skip_judging",
            label="振り分けを止める",
        ),
        Node(
            "pick_revision",
            "function",
            ("found", "rewrite", "none_left"),
            function="pick_revision",
            label="次の項目",
        ),
        Node(
            "chapter_rewrite",
            "subgraph",
            ("passed", "failed"),
            subgraph="chapter",
            exports=(
                "round",
                "failure_reason",
                "failure_note",
                "gate_problems",
                "review_issues",
                "materials_digest",
            ),
            label="章を書き直す（章の試行）",
        ),
        Node(
            "record_rewritten",
            "function",
            ("recorded",),
            function="record_rewritten",
            label="書き直したを記録",
        ),
        Node(
            "record_unrewritten",
            "function",
            ("recorded",),
            function="record_unrewritten",
            label="書き直せなかったを記録",
        ),
        Node(
            "revision_attempt",
            "subgraph",
            ("passed", "failed"),
            subgraph="revision",
            exports=(
                "round",
                "failure_reason",
                "failure_note",
                "gate_problems",
                "review_issues",
                "materials_digest",
            ),
            label="項目の試行",
        ),
        Node(
            "record_fixed", "function", ("recorded",), function="record_fixed", label="直したを記録"
        ),
        Node(
            "record_unfixed",
            "function",
            ("recorded",),
            function="record_unfixed",
            label="直らなかったを記録",
        ),
        Node(
            "summarize",
            "function",
            ("all_fixed", "some_set_aside"),
            function="summarize_revisions",
            label="まとめる",
        ),
        Node("fixed", "end", label="採用した項目をすべて直した"),
        Node("set_aside", "end", label="要確認の項目がある"),
        Node("no_design", "end", label="設計書がない"),
    ),
    edges=(
        Edge("load_revisions", "ready", "pick_judge_batch"),
        Edge("pick_judge_batch", "found", "judge"),
        Edge("pick_judge_batch", "none_left", "pick_revision"),
        Edge("judge", "done", "pick_judge_batch"),
        Edge("judge", "violated", "skip_judging"),
        Edge("judge", "error", "judge_error"),
        Edge("judge_error", "retry", "judge"),
        Edge("judge_error", "give_up", "skip_judging"),
        Edge("skip_judging", "skipped", "pick_revision"),
        Edge("load_revisions", "missing", "no_design"),
        Edge("pick_revision", "found", "revision_attempt"),
        Edge("pick_revision", "rewrite", "chapter_rewrite"),
        Edge("chapter_rewrite", "passed", "record_rewritten"),
        Edge("chapter_rewrite", "failed", "record_unrewritten"),
        Edge("record_rewritten", "recorded", "pick_revision"),
        Edge("record_unrewritten", "recorded", "pick_revision"),
        Edge("pick_revision", "none_left", "summarize"),
        Edge("revision_attempt", "passed", "record_fixed"),
        Edge("revision_attempt", "failed", "record_unfixed"),
        Edge("record_fixed", "recorded", "pick_revision"),
        Edge("record_unfixed", "recorded", "pick_revision"),
        Edge("summarize", "all_fixed", "fixed"),
        Edge("summarize", "some_set_aside", "set_aside"),
    ),
)


GRAPHS = (REVISION, REVISE)
