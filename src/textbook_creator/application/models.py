"""役ごとのモデル（仕様書 12.11）。本の途中で変わらないよう、バージョンを固定した名前で書く。"""

OPUS = "claude-opus-5-5"


SONNET = "claude-sonnet-5-5"


MODELS = {
    "requirements": OPUS,  # 要件定義の支援（画面の対話）
    "chat": OPUS,  # 右のチャット欄（使い方の説明役と、修正の聞き取り役）
    "research": SONNET,  # 調査エージェント
    "planner": OPUS,  # 計画エージェント
    "plan_reviewer": OPUS,  # 計画レビュー
    "writer": OPUS,  # 執筆
    "content_reviewer": OPUS,  # 内容の検査
    "citation_reviewer": OPUS,  # 出典の検査（Sonnet を試す候補。docs/design/models.md）
    "consistency_reviewer": OPUS,  # 仕上げの一貫性レビュー（全章を通して読む、長い推論）
    "figure_reviewer": OPUS,  # 仕上げの図のレビュー
    "finisher": SONNET,  # 仕上げエージェント（指摘どおりに表記・言い回し・図を直す）
    "code_verifier": OPUS,  # コードの検証役（サンドボックスで動かす。#68）
    "revision_judge": OPUS,  # 修正項目の振り分け役（直す・重複・問題なしに分け、直し方を決める）
    "external_grader": OPUS,  # 評価の基盤の LLM の採点役（公開に出ている本をあとから採点。#346）
}
