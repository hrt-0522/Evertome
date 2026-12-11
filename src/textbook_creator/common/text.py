"""文字列の共通処理（標準ライブラリだけ）。"""


def shorten(text: str, limit: int) -> str:
    """空白（改行を含む）を 1 つに詰め、limit 文字を超えたら「…」で切る。"""
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"
