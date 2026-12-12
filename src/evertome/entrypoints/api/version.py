"""API のバージョンと、入口の URL の前に付ける道（docs/design/api.md 2 節）。"""

API_PREFIX = "/api/v1"  # 大きなバージョン。壊す変更は v2 を作って並べる（docs/design/api.md 2 節）
API_VERSION = "1.0.0"  # OpenAPI の info.version。足す変更で小さい番号を上げる
