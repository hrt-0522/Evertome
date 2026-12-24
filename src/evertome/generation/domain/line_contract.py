"""固定の数直線で表示できるもの。計画・読者向け説明・実表示の共通契約。"""

import re
import unicodedata

INK = "#573c90"
RGB = "rgb(" + ", ".join(map(str, bytes.fromhex(INK[1:]))) + ")"
# 指標名、記号、形の呼称、SVG の輪郭
KEYS = {
    "mean": ("平均", "◆", "ひし形", "M0 -7 7 0 0 7 -7 0Z"),
    "median": ("中央値", "▲", "三角", "M0 -7 7 7 -7 7Z"),
    "min": ("最小値", "■", "四角", "M-6 -6H6V6H-6Z"),
    "max": ("最大値", "✚", "十字", "M-2 -7H2V-2H7V2H2V7H-2V2H-7V-2H-2Z"),
}
MARKS = {k: v[1] for k, v in KEYS.items()}
LEGEND = "、".join(f"{name}は{symbol}（{shape}）" for name, symbol, shape, _ in KEYS.values())
GUIDE = (
    f"数直線の固定凡例は{LEGEND}。全て同じ紫色（{INK}）。"
    "選んだ観測点の色と混同しない。本文・条件・選択肢・補足では未指定の印を作らず、迷えば指標名だけで説明。"
    "series の結果と正答・選択肢・解説は小数第7位を四捨五入し最大6桁、末尾の0は省略。"
    "表示桁や印を変更する規約を作らない。明示要件と矛盾する場合は要件未達を残す。"
)
_NAMES = "|".join(v[0] for v in KEYS.values())
_SHAPE = r"[◆▲■✚●○◇△□▼★]|ひし形|三角|四角|十字|丸印|円形|星形|破線"
_COLOR = r"(?:赤|青|緑|黄|黒|白|橙|桃|茶|紫|オレンジ|ピンク|グレー)(?:色|い)?|#[0-9a-fA-F]{6}"
_SIGN = rf"(?:{_COLOR})(?:の)?(?:{_SHAPE})?|(?:{_SHAPE})"
_LINK = r"(?:の印|のマーカー|の位置)?(?:は|が|を|に|の|で|=|:|→|を示す|を表す)?[「(]?"
_PAIR = re.compile(rf"({_NAMES}){_LINK}({_SIGN})|({_SIGN})(?:形)?{_LINK}({_NAMES})")


def wrong_mark(text: str) -> bool:
    text = re.sub(r"\s+", "", unicodedata.normalize("NFKC", text))
    text = (
        text.replace("平均値", "平均")
        .replace("菱形", "ひし形")
        .replace("ひし型", "ひし形")
        .replace("正方形", "四角")
        .replace("プラス印", "十字")
    )
    for color in re.findall(rf"({_COLOR})の?(?:{_SHAPE})", text):
        if color.lower() not in ("紫", "紫色", INK):
            return True
    for left, right, sign, name in _PAIR.findall(text):
        symbol, shape = next(v[1:3] for v in KEYS.values() if v[0] == (left or name))
        sign = (right or sign).lower()
        color = re.match(_COLOR, sign)
        if color and color[0] not in ("紫", "紫色", INK):
            return True
        if re.sub("^" + _COLOR, "", sign).removeprefix("の") not in ("", symbol, shape):
            return True
    return False


def wrong_precision(text: str) -> bool:
    """表示規約を見る。入力刻みや特定の例の桁数とは区別する。"""
    for clause in re.split("[。！\\n]", unicodedata.normalize("NFKC", text)):
        if not re.search(
            _NAMES + "|数列|数値|数直線|表示|割り切れ|計算結果|正答|選択肢|series", clause
        ):
            continue
        if re.search("入力|刻み|小数点以下の桁数は指定しない", clause):
            continue
        for n, mode in re.findall(
            r"小数(?:点以下|点|第|以下)?\s*(?:第|最大)?(\d+)\s*(?:桁|位)(を四捨五入|で四捨五入|固定|切り捨て|切り上げ)?",
            clause,
        ):
            if mode in ("固定", "切り捨て", "切り上げ") or int(n) != (7 if mode else 6):
                return True
    return False


def display_conflict(text: str) -> bool:
    return wrong_mark(text) or wrong_precision(text)
