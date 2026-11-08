"""役ごとのモデル（仕様書 12.11）。本の途中で変わらないよう、版を固定した名前で書く。"""

OPUS = "claude-opus-5-5"
SONNET = "claude-sonnet-5-5"

MODELS = {
    "requirements": OPUS,  # 要件定義の支援（画面の対話）
    "research": SONNET,  # 調査エージェント
    "planner": OPUS,  # 計画エージェント
    "plan_reviewer": OPUS,  # 計画レビュー
}
