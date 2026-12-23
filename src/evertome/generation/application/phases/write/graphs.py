"""実行フェーズのグラフ。

write（実行）：設計書を読む → 次の章 → 章の試行（子グラフ）→ 合格・不合格を記録 → 次の章 …
  全章が終わったら終わる。試行の上限まで不合格の章は要確認にして脇に置き、ほかの章を進める
chapter（章の試行）：周を始める → 執筆 → 差分と書き出し → 内容の検査 → 出典の検査
  → （コードの検証が入っていて、章にコードがあれば）コードの検証 → 関門
  → 不合格で周が残っていれば、周を始めるに戻る
"""

from evertome.workflow import Edge, Graph, Node

AGENT_OUTCOMES = ("done", "error", "violated")


VERSION = "2"  # 2：コードの検証を足した（#68）


CHAPTER = Graph(
    name="chapter",
    version=VERSION,
    entry="prepare_round",
    label="章の試行",
    # 章の 1 試行を 1 つのトレースにする（#348）。版は変えない（再開した古い試行は
    # 前のトレースのまま続く）
    own_trace=True,
    nodes=(
        Node(
            "prepare_round",
            "function",
            ("ready", "stale"),
            function="prepare_round",
            label="周を始める",
        ),
        Node("writer", "agent", AGENT_OUTCOMES, role="writer", label="執筆"),
        Node(
            "prepare_review",
            "function",
            ("ready",),
            function="prepare_review",
            label="差分と書き出し",
        ),
        Node(
            "content_reviewer",
            "agent",
            AGENT_OUTCOMES,
            role="content_reviewer",
            label="内容の検査",
        ),
        Node(
            "citation_reviewer",
            "agent",
            AGENT_OUTCOMES,
            role="citation_reviewer",
            label="出典の検査",
        ),
        Node(
            "plan_verify",
            "function",
            ("verify", "skip"),
            function="plan_verify",
            label="検証するか",
        ),
        Node("code_verifier", "agent", AGENT_OUTCOMES, role="code_verifier", label="コードの検証"),
        Node(
            "verify_error",
            "function",
            ("retry", "give_up"),
            function="verify_error",
            label="試し直す",
        ),
        Node("gate", "function", ("passed", "failed"), function="gate", label="関門"),
        Node("mark_invalid", "function", ("set",), function="mark_invalid", label="無効にする"),
        Node(
            "writer_error",
            "function",
            ("retry", "give_up"),
            function="writer_error",
            label="試し直す",
        ),
        Node(
            "content_error",
            "function",
            ("retry", "give_up"),
            function="content_error",
            label="試し直す",
        ),
        Node(
            "citation_error",
            "function",
            ("retry", "give_up"),
            function="citation_error",
            label="試し直す",
        ),
        Node("passed", "end", label="合格"),
        Node("failed", "end", label="不合格"),
    ),
    edges=(
        Edge("prepare_round", "stale", "failed"),
        Edge("prepare_round", "ready", "writer"),
        Edge("writer", "done", "prepare_review"),
        Edge("writer", "violated", "mark_invalid"),
        Edge("writer", "error", "writer_error"),
        Edge("writer_error", "retry", "writer"),
        Edge("writer_error", "give_up", "failed"),
        Edge("prepare_review", "ready", "content_reviewer"),
        Edge("content_reviewer", "done", "citation_reviewer"),
        Edge("content_reviewer", "violated", "mark_invalid"),
        Edge("content_reviewer", "error", "content_error"),
        Edge("content_error", "retry", "content_reviewer"),
        Edge("content_error", "give_up", "failed"),
        Edge("citation_reviewer", "done", "plan_verify"),
        Edge("plan_verify", "verify", "code_verifier"),
        Edge("plan_verify", "skip", "gate"),
        Edge("code_verifier", "done", "gate"),
        Edge("code_verifier", "violated", "mark_invalid"),
        Edge("code_verifier", "error", "verify_error"),
        Edge("verify_error", "retry", "code_verifier"),
        Edge("verify_error", "give_up", "failed"),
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


WRITE = Graph(
    name="write",
    version=VERSION,
    entry="load_design",
    label="実行",
    nodes=(
        Node(
            "load_design",
            "function",
            ("ready", "missing"),
            function="load_design",
            label="設計書を読む",
        ),
        Node(
            "pick_chapter",
            "function",
            ("found", "none_left"),
            function="pick_chapter",
            label="次の章",
        ),
        Node(
            "chapter_attempt",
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
            label="章の試行",
        ),
        Node(
            "record_passed", "function", ("recorded",), function="record_passed", label="合格を記録"
        ),
        Node(
            "record_failed",
            "function",
            ("recorded",),
            function="record_failed",
            label="不合格を記録",
        ),
        Node(
            "summarize",
            "function",
            ("all_passed", "some_set_aside"),
            function="summarize",
            label="まとめる",
        ),
        Node("written", "end", label="全章が合格した"),
        Node("set_aside", "end", label="要確認か素材待ちの章がある"),
        Node("no_design", "end", label="設計書がない"),
    ),
    edges=(
        Edge("load_design", "ready", "pick_chapter"),
        Edge("load_design", "missing", "no_design"),
        Edge("pick_chapter", "found", "chapter_attempt"),
        Edge("pick_chapter", "none_left", "summarize"),
        Edge("chapter_attempt", "passed", "record_passed"),
        Edge("chapter_attempt", "failed", "record_failed"),
        Edge("record_passed", "recorded", "pick_chapter"),
        Edge("record_failed", "recorded", "pick_chapter"),
        Edge("summarize", "all_passed", "written"),
        Edge("summarize", "some_set_aside", "set_aside"),
    ),
)


GRAPHS = (CHAPTER, WRITE)
