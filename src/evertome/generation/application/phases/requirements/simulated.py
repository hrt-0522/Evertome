"""要件定義の作り物のセッション（画面を試すときだけ。利用枠を使わない）。

決まった順に選択肢で聞き、答えを下書きに入れる。
"""

from typing import Any

from evertome.generation.application.dialog import Question
from evertome.generation.application.phases.requirements.model import TurnResult

STEPS: list[tuple[str, Question, str]] = [
    (
        "audience",
        Question(
            "audience",
            "誰に読んでほしいですか。",
            "single",
            ("エンジニアになったばかりの人", "現場のエンジニア", "設計を決める立場の人"),
        ),
        "テーマは分かりました。まず読者を決めましょう。",
    ),
    (
        "goals",
        Question(
            "goals",
            "読み終えた人ができるようになることは。",
            "multiple",
            (
                "エージェントのループを自分で組める",
                "道具の呼び出しを安全に設計できる",
                "評価を作って品質を測れる",
                "本番で動かして観測できる",
            ),
        ),
        "次は、読み終えたときのゴールです。",
    ),
    (
        "in_scope",
        Question(
            "in_scope",
            "扱う話題を選んでください。",
            "multiple",
            (
                "エージェントのループ",
                "道具の呼び出し",
                "メモリとコンテキスト",
                "評価",
                "オブザーバビリティ",
                "マルチエージェント",
            ),
        ),
        "範囲を決めます。",
    ),
    (
        "volume",
        Question("volume", "分量の目安は。", "single", ("4 部 12 章", "6 部 20 章", "7 部 30 章")),
        "分量です。",
    ),
    (
        "style",
        Question("style", "文体は。", "single", ("です・ます", "だ・である"), False),
        "文体を選んでください。",
    ),
    (
        "sources_policy",
        Question(
            "sources_policy",
            "根拠にする資料の方針は。",
            "single",
            ("公式ドキュメントを優先し、確認日を書く", "論文と公式ドキュメント"),
        ),
        "根拠の資料の方針です。",
    ),
    (
        "done_definition",
        Question(
            "done_definition",
            "何が揃えば完成ですか。",
            "single",
            ("全章が検査に合格し、通しの確認が済んだら", "全章の初稿が揃ったら"),
        ),
        "最後に、完成の条件です。",
    ),
]


def simulated_turn(conversation: list[dict[str, Any]], draft: dict[str, Any]) -> TurnResult:
    last = next((e for e in reversed(conversation) if e["role"] == "user"), {})
    answers = last.get("answers", {})
    patch: dict[str, Any] = {}
    if not draft.get("theme") and last.get("text"):
        patch["theme"] = last["text"]
        patch["title"] = last["text"][:30]
    for key, value in answers.items():
        list_field = key in ("goals", "in_scope")
        patch[key] = (value if isinstance(value, list) else [value]) if list_field else value
    merged = {**draft, **patch}
    for key, question, message in STEPS:
        if not merged.get(key):
            return TurnResult(message, [question], patch)
        if key == "in_scope" and len(merged[key]) < 3:
            return TurnResult(
                "章立ての材料にするので、扱う話題は 3 つ以上選んでください。", [question], patch
            )
    return TurnResult(
        "必要なことは決まりました。右の要件書を確かめて、よければ「作る」を押してください。",
        [],
        patch,
        True,
    )
