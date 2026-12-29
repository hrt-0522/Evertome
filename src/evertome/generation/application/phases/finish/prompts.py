"""仕上げフェーズの役に渡す指示。

内容の正しさは実行フェーズで章ごとに確かめ済み。仕上げは本を 1 冊として通して見て、
章をまたぐ揃い（表記・用語・言い回し・図）を整え、食い違いを人に回す（docs/design/overview.md）。
"""

from collections.abc import Sequence
from typing import Any

from evertome.generation.application.prompts import (
    CHECK_FORM,
    FIGURE_RULES,
    STYLE_RULES,
    book_context,
    design_pages,
    json_block,
    materials_section,
)
from evertome.generation.domain.revisions import RevisionItem

KINDS = """## 指摘の種類

- 表記：同じものの書き方の揺れ（全角・半角、送り仮名、カタカナの長音、数字と単位の書き方など）
- 用語：同じ概念を章によって違う言葉で呼んでいる。台帳と違う言い方
- 言い回し：章によって文体や言い回しの癖が大きく違い、1 冊として読みにくいところ
- 図：図の描き方の揃い（同じ意味に違う色・部品、凡例と本文の食い違い、文字の重なりやはみ出し）
- 食い違い：章と章で、事実・勧め・定義・数値・説明が矛盾している。章どうしの参照（「第 7 章で説明した」）の先が違う。同じ説明が重複している

指摘（problem・fix・location）と要約は、日本語で書きます（著者が画面で読みます）。

表記・用語・言い回し・図は、仕上げエージェントがあなたの fix のとおりに直します。食い違いは仕上げでは直さず、修正のフェーズで振り分け役が原稿と照らして、直し方を決めるか著者に聞くかを決めます。食い違いの fix には「人が判断する」と書かず、原稿を確かめたうえで、どちらを正とするのがよいかの案とその根拠を書きます（振り分け役がそのまま使えるように）。
直すのに掲載コード（本文のコード欄、`code/` のファイル、その出力）を変える必要がある指摘は、種類によらず touches_code を true にします。本文とコードを一緒に直して動かし直すため、修正のフェーズに回します。同じ揺れが地の文とコードの両方にあるときは、指摘を 2 件に分けます。
内容の正しさ（資料が主張を支えているか）は、実行フェーズで章ごとに確かめ済みです。ここでは見直しません。"""


READ_ONLY = """あなたは本文を直しません。ファイルは何も書き換えないでください（書き換えると、この回は無効になります）。"""


def pages_list(pages: list[dict[str, str]]) -> str:
    return "\n".join(
        f"- {page['id']}：{page['title']}（`manuscript/{page['id']}/draft.html`）" for page in pages
    )


KNOWN_LIMIT = 60


def known_items_section(items: Sequence[RevisionItem], pages: list[str] | None) -> str:
    """このページに関わる、待っている項目と見送った項目（pages が None なら本全体）。"""

    def line(item: RevisionItem) -> str:
        reason = item.history[-1].note if item.status == "declined" and item.history else ""
        return f"- {item.id}（{'、'.join(item.pages)}）{item.problem[:160]}" + (
            f"：見送った理由 {reason[:160]}" if reason else ""
        )

    related = [item for item in items if pages is None or set(pages) & set(item.pages)]
    waiting = [i for i in related if i.status in ("candidate", "accepted", "fixing", "needs_human")]
    declined = [item for item in related if item.status == "declined"]
    if not waiting and not declined:
        return ""
    return "\n\n".join(
        [
            "## もう記録してある指摘\n\n"
            "前の仕上げや読者から届き、修正のフェーズで直すのを待っているものと、確かめて見送ったもの。"
            "同じ問題は findings に入れない。待っている項目に入っていない場所に同じ問題があるときと、"
            "見送った理由が今の原稿に当てはまらないときだけ、項目の番号と違いを problem に書いて入れる。",
            "### 待っている\n\n" + ("\n".join(map(line, waiting[-KNOWN_LIMIT:])) or "（なし）"),
            "### 見送った\n\n" + ("\n".join(map(line, declined[-KNOWN_LIMIT:])) or "（なし）"),
        ]
    )


def part_review_prompt(
    requirements: dict[str, Any],
    design: dict[str, Any],
    group_title: str,
    pages: list[dict[str, str]],
    ledger_text: str,
    known: Sequence[RevisionItem] = (),
) -> str:
    return "\n\n".join(
        [
            f"あなたは「{design['outline']['title']}」の一貫性レビュー役です（1 段目：部ごとに読む）。"
            "本はもう書き上がっています。部の中を通して読み、章をまたぐ揃いを見ます。人は見ていません。",
            f"## 今回読む部：{group_title}\n\n{pages_list(pages)}\n\n"
            "それぞれの原稿を最初から最後まで読みます。読み切れなかった章は limitations に書きます（読んだふりをしない）。"
            "原稿に参考文献の節はありません。参考文献は `manuscript/<章>/references.tsv` にあり、ページを組むときに章末へ並べるので、節がないことは指摘しません。",
            materials_section(design, [page["id"] for page in pages]),
            KINDS,
            known_items_section(known, [page["id"] for page in pages]),
            "## 決めごと台帳（本全体でぶれてはいけないこと）\n\n" + ledger_text,
            book_context(requirements, design),
            "## 返すもの（構造化した出力）\n\n"
            "- summary：この部の所見\n"
            "- findings：この部の中の指摘（表記・用語・言い回し・食い違い。図は別の役が見る）\n"
            "- part_summary：この部で言っていること。あとで部をまたぐ食い違いを探すのに使うので、ほかの部と食い違いうる主張・勧め・定義・数値・章どうしの参照を、1 行 1 件で章の ID を添えて書く\n"
            "- ledger_candidates：台帳にまだなく、本全体でぶれてはいけない決めごとのうち、2 つ以上のページに関わるもの（用語の書き方、数値、製品の名前とバージョンなど）。書き方の決めごとは、いま原稿で実際にぶれているものだけを挙げ、avoid に、原稿にある言い方をそのまま書く（出てこない言い方を先回りして禁じたものは、台帳に入らない）。1 つの章だけの言い方は、候補にせず findings で直す。同じ決めごとを、言い方を変えて重ねて出さない。avoid には、どの文脈で本文に出ても誤りになる揺れの文字列だけを書く（「道具」のように普通の言葉としても使う語や、数字 1 文字は書かない）。台帳の決まりと逆のことは候補にしない\n"
            "- limitations：読み切れなかったこと",
            READ_ONLY,
        ]
    )


def cross_review_prompt(
    requirements: dict[str, Any],
    design: dict[str, Any],
    part_reviews: list[dict[str, Any]],
    ledger_text: str,
    known: Sequence[RevisionItem] = (),
) -> str:
    summaries = [
        {"part": review["title"], "part_summary": review.get("part_summary", [])}
        for review in part_reviews
    ]
    return "\n\n".join(
        [
            f"あなたは「{design['outline']['title']}」の一貫性レビュー役です（2 段目：本全体を照らす）。"
            "部ごとのレビューが、それぞれの部で言っていることを要約しました。それを並べて、部をまたぐ食い違いを探します。人は見ていません。",
            "## 部ごとの要約\n\n" + json_block(summaries),
            "## 手順\n\n"
            "1. 要約を並べ、部をまたいで食い違っていそうなところ（同じものへの違う勧め・定義・数値、参照の先の違い、重複）を挙げる。\n"
            "2. 挙げたところは、原稿（`manuscript/<章>/draft.html`）を開いて確かめる。要約だけで食い違いと決めない。\n"
            "3. 確かめて食い違っていたものだけを findings にする。部の中の指摘は、もう 1 段目で出ているので繰り返さない。",
            materials_section(design, design_pages(design)),
            KINDS,
            known_items_section(known, None),
            "## 決めごと台帳\n\n" + ledger_text,
            book_context(requirements, design),
            "## 返すもの（構造化した出力）\n\n- summary\n- findings：部をまたぐ指摘\n- limitations：確かめられなかったこと",
            READ_ONLY,
        ]
    )


def figure_review_prompt(design: dict[str, Any], group_title: str, figures: list[str]) -> str:
    listed = "\n".join(f"- `figures/{name}.html` → `site/images/{name}.png`" for name in figures)
    return "\n\n".join(
        [
            f"あなたは「{design['outline']['title']}」の図のレビュー役です。本はもう書き上がっています。"
            f"「{group_title}」の図を並べて見て、本 1 冊としての描き方の揃いを見ます。人は見ていません。",
            f"## 見る図\n\n{listed}\n\nPNG は Read で開いて、画像として見ます。本文での使われ方は `manuscript/<章>/draft.html` で確かめます。",
            "## 見ること\n\n"
            "- 同じ意味に同じ色・部品を使っているか（下の図の描き方の決まり）。凡例・キャプションと色の意味が合っているか\n"
            "- 文字が線や枠に重なっていないか、はみ出していないか、小さすぎないか\n"
            "- 同じものを図によって違う名前で書いていないか\n"
            "- 図とキャプション・本文が食い違っていないか（食い違いは kind を「食い違い」に）",
            FIGURE_RULES.format(number2="NN"),
            "## 返すもの（構造化した出力）\n\n- summary\n- findings：kind は「図」（直せるもの）か「食い違い」（修正の振り分け役に回す。fix にどちらを正とするのがよいかの案と根拠）。pages に章の ID、location に図の番号とファイル名、fix に図の HTML をどう直すか\n- limitations\n\n指摘と要約は、日本語で書きます（著者が画面で読みます）。",
            READ_ONLY,
        ]
    )


def finisher_prompt(
    requirements: dict[str, Any],
    design: dict[str, Any],
    findings: list[dict[str, Any]],
    ledger_text: str,
    check_command: str,
) -> str:
    style = requirements.get("style", "です・ます")
    numbered = [
        {"番号": finding.get("番号", index), **finding} for index, finding in enumerate(findings)
    ]
    return "\n\n".join(
        [
            f"あなたは「{design['outline']['title']}」の仕上げエージェントです。人は見ていません。"
            "レビューの指摘のうち、表記・用語・言い回し・図だけを、指摘の fix のとおりに直します。"
            "指摘は束に分けて渡しており、この回に渡すのはその 1 束です。"
            "内容（事実・主張・構成）は変えません。判断が要るものは直さず、理由を返します。",
            "## 直す指摘\n\n" + json_block(numbered),
            materials_section(design, [page for finding in findings for page in finding["pages"]]),
            "## 手順\n\n"
            "1. 指摘を 1 件ずつ、該当する原稿（`manuscript/<ページ>/draft.html`）か図（`figures/*.html`）を開いて直す。直すのは指摘の箇所だけ。\n"
            "2. 直すと意味が変わってしまう、指摘が誤っている、と判断したものは直さず、results に理由を書く。\n"
            f"3. 直した章ごとに機械の検査を動かす：`{check_command} <章>`。直しで新しく出た問題はなくす。{CHECK_FORM}\n"
            "4. 指摘の 1 件ごとの結果を返す。",
            "## done にしてよいもの\n\n"
            "done=true は、この回の終わりに、該当するファイルを Read か Grep で開き、指摘の箇所が fix のとおりになっているのを自分の目で確かめたものだけにする。"
            "直しがはじめから入っていた（ほかの束や前の回が直した）ものも、確かめたうえで done=true にし、note にそう書く。"
            "確かめていないもの、確かめられなかったものは done=false にし、note に理由を書く。推測で done にしない。"
            "results には、渡した指摘の番号をすべて 1 件ずつ入れる（報告のない番号は、直さなかったとして扱う）。",
            "## 決めごと台帳（必ず守る）\n\n" + ledger_text,
            FIGURE_RULES.format(number2="NN"),
            STYLE_RULES.format(style=style),
            "## やってはいけないこと\n\n"
            "- 指摘にない箇所を直すこと。事実・主張・節の構成を変えること\n"
            "- 判定や記録（`finish/`・`revise/`・`write/` の下）、設計書（`design/`）、要件書（`requirements/`）を書き換えること（書き換えると無効になる）\n"
            "- 掲載コード（本文のコード欄、`code/` のファイル、検証時の出力）を変えること。本文の側だけを直すと、コードのファイルとずれる。直すのに要るなら、その指摘は何も変えずに done=false・needs_code=true にする（修正のフェーズで本文と一緒に直す）\n"
            "- 人に質問すること",
            "## 返すもの（構造化した出力）\n\n- summary：直したことの要約\n- results：指摘の番号ごとに、直したか（done）と、何をどう直したか・どう確かめたか・直さなかった理由（note）",
        ]
    )
