"""API の送る中身と答えの型（OpenAPI の components になる）。

約束の正本はこの型。application の dict はここで型に通してから返す
（足りない・余分な項目は 500 になり、テストで見つかる）。決まりは docs/design/api.md 2 節。
"""
