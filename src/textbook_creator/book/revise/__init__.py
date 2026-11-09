"""修正フェーズ：できあがった本を、人の指摘・読者のフィードバック・機械の検査で直し続ける。

- items.py：修正項目（形・読み書き・状態の移り方）
- checks.py：機械の検査の誤りを、修正項目の候補にする
- graphs.py・nodes.py・roles.py・prompts.py・schemas.py：直すループ（グラフ revise）
- simulated.py：作り物のセッションで直すループを通すときの、役の出力
"""
