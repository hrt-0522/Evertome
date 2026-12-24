"""編集指示・図の順と分岐・代替説明の規則。"""

import re

from .materials import Practice


def editorial(text: str) -> bool:
    """教材の作成・配置・開示を指示する文は読者への補足として使わない。"""
    return bool(
        re.search(
            r"details|<summary|<!--material:|fallback|執筆(者|役)|編集者|原稿に|"
            r"(?:JS|JavaScript).{0,12}(?:無効|なくても|なし).{0,50}(?:書く|載せ|表示させ|配置)|"
            r"(?:答え|解答|正解|計算過程|設問|本文|選択肢).{0,40}"
            r"(?:書く|書いて|載せ|記載|配置|表示する|隠す|入れる|折り[畳た]|示すこと)",
            text,
            re.I | re.S,
        )
    )


def diagram_instruction(text: str) -> bool:
    return editorial(text) or bool(
        re.search(
            r"(?:図示|作図|描画|図を作成)(?:する|して|せよ|[。.]?$)|"
            r"描(?:くこと|いてください|け$)|図にする|(?:示す|記す|配置する)こと|"
            r"(?:図|矢印|ラベル|ボックス|枠|色).{0,32}"
            r"(?:配置する|結ぶ|つなぐ|付ける|置く|描く|示すように|してください|すること)[。.]?$",
            text,
            re.S,
        )
    )


def supplement(p: Practice, fallback: str) -> str:
    if editorial(fallback) or any(
        fallback in (t.result, t.why, t.question) or t.question in fallback for t in p.trials
    ):
        return ""
    return fallback


def figure_first(text: str) -> bool:
    """図を前提にした作業と、図の直後に解く指定を一つの文の中で探す。"""
    for sentence in re.split(r"[。！？!?\n]", text):
        match = re.search(
            r"図(?:を|で手順を)(?:見て|読んで|確認して)から"
            r"|図の(?:あと|後|直後)に.{0,40}?(?:紙上の問題|演習|練習問題|設問|問題を解)"
            r"|図の手順を.{0,20}?紙に(?:書き|写し)ながら(?:進め|解|計算)",
            sentence,
        )
        if match and not re.match(
            r"[^、,]{0,16}(?:なら(?:ば)?[、, ]|としたら|の場合は|置かない|設けない|配置しない)",
            sentence[match.end() :],
        ):
            return True
    return False


def parallel_conditions(labels: list[str]) -> bool:
    """単独の「なら」は仮定や順次手順にも現れる。同じ判断対象の別条件を探す。"""
    previous = None
    for label in labels:
        condition = re.match(
            r"([^、,。]+?)(の場合|のとき|の時は|ならば|なら(?=[、,：:\s]|$))", label
        )
        if not condition or label.startswith(("次に", "その後", "続いて", "あなた", "読者")):
            previous = None
            continue
        parts = re.split("[がは]", condition[1], maxsplit=1)
        if len(parts) == 1 and condition[2] == "なら":
            # 「初めてなら」のような読者への助言から分岐を推定しない。
            previous = None
            continue
        subject, value = parts if len(parts) == 2 else ("", parts[0])
        if previous and previous[0] == subject and previous[1] != value:
            return True
        previous = (subject, value)
    return False


def instruction(text: str) -> bool:
    return editorial(text) or bool(
        re.search(
            r"(?:読者|学習者|生徒|ユーザー)(?:に|へ).{0,60}(?:させ|促す|示す|提示|答えさ|選ばせ|考えさ|見せ|気づかせ)|"
            r"(?:比較|操作|確認|観察|移動|追加|予想|入力)させ(?:る|ます|て)|"
            r"(?:凡例|印|点|破線|数直線|スライダー|ボタン).{0,24}(?:描画|実装|配置|表示)(?:する|して|させ|せよ|すること)",
            text,
        )
    )
