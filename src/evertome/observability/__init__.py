"""観測の基盤（docs/design/observability.md、ADR 0091）。

記録（スパン）を置く・読む・集計する。記録を作るのはエンジンほか記録を出す側で、名前と形は
約束 2（contracts/telemetry.py）だけで知る。生成・評価・配布・エンジンとは互いに import しない。
中は domain（決まり・口）・application（問いごとの手順）・adapters（記録のファイル）に分ける。
"""
