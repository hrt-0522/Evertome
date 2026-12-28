"""計画エージェントと計画レビューへの指示。"""

import json
from collections.abc import Sequence
from typing import Any

from evertome.generation.application.prompts import (
    INLINE_GUIDE,
    INLINE_REVIEW,
    LISTING_GUIDE,
    LISTING_REVIEW,
)
from evertome.generation.application.stage_guide import (
    MOTION_GUIDE,
    MOTION_REVIEW,
    STAGE_GUIDE,
    STAGE_REVIEW,
)
from evertome.generation.domain.design import chapter_numbers
from evertome.generation.domain.line_contract import GUIDE


def dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=1)


def outline_prompt(
    requirements: dict, previous: dict | None, feedback: list[dict], round_number: int
) -> str:
    parts = [
        GUIDE,
        "あなたは技術書の計画エージェントです。要件書から、本全体の構成（部・章・用語・決まり）を決めます。",
        "章の中の節や図は、このあと部ごとに別のセッションで決めます。ここでは章の範囲と順番、章どうしのつながりに集中してください。",
        "## 決まり",
        "- 要件書の「分量」に合わせて部と章の数を決める。読者が前から順に読めば分かる順番にする",
        "- 要件書で読者に約束した操作を省略せず担当章の interactions に一度だけ割り当てる。requirement は要件から抜粋。連続的に試せることを単なる二択で代用しない。mode は数直線で観測値の追加・移動なら series（metrics に mean,median,sum,min,max,range,count,change から必須のもの）、二条件の比較なら compare、専用図なら secant,difference,gradient,chain,descent,paths,derivative,direction,boundary のいずれか。手順を1手ずつ進める図、値を変えて形や結果を見る図なら stage。読者がその場で書き換えて実行するプログラムなら code（掲載コード listings で実現する）。どれでも実現できない操作・観測量だけ unsupported。本全体への約束は、それを最初に果たす章に割り当てる。紙で解く課題も paper として含める。順序・分岐・単位の指定は同じ interaction の figure_position（図が演習の before/after）、layout（flow/branch）、answer_order（result-first/reason-first/数列の昇順が先なら ascending-first）、unit（数列の入力単位）に原文から必ず転記。指定なしは null。明示の要求がないときは空でよい。",
        "- 数直線を使う要件は比較する指標を同一の interactions 項目の metrics に全て列挙。位置の印は mean,median,min,max だけ。静的な数直線は paper、値の追加や移動は series。数値のみの量に印を求める場合は unsupported。",
        "- 章どうしで範囲が重ならないようにし、重なりそうなら out_of_scope に「どの章に任せるか」を書く",
        "- 依存（depends_on）は前の章だけにする",
        "- 本の中で表記を揃える用語を glossary に、最初に定義する章と一緒に書く",
        "- 要件書で決めきれなかったことは、止めずに妥当な案を選び、assumptions に「何をどう仮定したか」を書く",
        "- 製品やサービスの今の状況が要る判断は、WebSearch と WebFetch で確かめる",
        "- 執筆エージェントが自分では用意できず、人が入手して置く必要のある素材（公式のアイコン、ロゴ、配布されているデータなど。要件書が使うことを求めているもの）は required_assets に書く。入手先は公式の配布ページを WebSearch と WebFetch で確かめ、人がそのとおりにやれば置ける手順（取ってくるもの、展開のしかた、置くファイル）を steps に書く。素材がなければ空にする",
        f"## 計画の周：{round_number}",
        "## 要件書",
        dump(requirements),
    ]
    if previous:
        parts += ["## 前の周の構成", dump(previous)]
    if feedback:
        parts += [
            "## 直すこと（計画レビューと機械の検査の指摘）",
            dump(feedback),
            "指摘の 1 件ごとに直してください。指摘されていないところは、むやみに変えないでください。",
        ]
    parts.append("構成を JSON で返してください。")
    return "\n\n".join(parts)


def detail_prompt(
    requirements: dict, outline: dict, part_id: str, previous: dict | None, feedback: list[dict]
) -> str:
    parts = [
        "あなたは技術書の計画エージェントです。決まった本の構成のうち、1 つの部の章を、執筆エージェントに渡せる大きさのタスクに分けます。",
        f"## 対象の部：{part_id}",
        "## 決まり",
        "- 構成にある、この部の章をすべて細分化する（章を足したり減らしたりしない）",
        "- 節（sections）は、1 つのセッションで書ける大きさにし、書くことを points に箇条で書く",
        MOTION_GUIDE,
        "- 新規の points は文字列を避け、説明ごとに topic、学習目標 goal、動かし方 motion、教材 kinds、選択理由 reason、静的な代替 fallback を書く。節内の説明順に配置する。図 SVG、動く図 stage、アニメーション、動画、実行できるコードエディタで何を見せ試せるかを先に考え、自律的に複数選択してよい。motion が none なら文章のみも可。種類別の最低数はない。",
        LISTING_GUIDE,
        INLINE_GUIDE,
        STAGE_GUIDE,
        "- 構成の interactions と同じ機能と観測量を適切な説明の practice に具体化。mode が stage なら動く図、code なら fallback のない listings で果たす。できなければ章の unmet に要件と理由を残す。",
        "- 未対応の教材は実装を要求せず代替を本文に残す。表現の不足は findings の gap、既存部品の不具合は defect、設定誤りは configuration に分ける。",
        "- video は代替説明 description と、字幕付き更新動画の gradient（animation と同じ指定）か、assets 内の既存 WebM の file と書き起こし transcript のどちらか。外部URL不可。",
        "- animation は gradient-v1（損失 x²、読者が学習率を変えて図と数表を比較可能）。初期値 start、学習率 rate、更新回数 steps（1〜20）と最終 x の期待値 expected を指定。",
        "- 掲載コード（listings）は、読者がその場で書き換えて実行できる。同じ計算を確かめるだけなら editor を足さず、掲載コードの入力を変えさせる。editor は、整数の式を一つ変えて試せば足りるときだけ使い、何を確かめるかを goal に書く。editor は language=python-int-v1。source は9桁以内の整数、変数への代入と print(式) を1行1文、式に + - * // の演算は1回まで。expected に出力を書く。他言語は表示だけ。",
        "- 同じ目標でコードの結果を学習率として試す場合だけ link=rate-percent を指定。editor の出力は1〜150の整数1つ（%）、animation.rate はその値÷100。例は print(25) と 0.25。動画を添えるなら video.gradient は初期の animation と同一。図は手順を示し、fallback に初期結果の読み方を書く。独立した教材は link を省く。",
        "- 新しい図は svg に labels（直列2〜12個、分岐なら共通手順1〜12個と branches に条件ごとの終端2〜6個。各180字以内）と description（400字以内）を指定。figures は既刊HTML図専用で新規は空。表せない場合は代替と不足を記録。",
        "- 図（figures）とコード（code）は、何を分からせるためのものかを purpose に書く。figures は書く役が HTML で描く静止した図だけ。svg・stage など組み立てで作られる図は入れない",
        "- 章の終わりの参考文献の一覧は、実行フェーズのプログラムが本文の出典から作る。参考文献・参考資料の節や、それを書く points は入れない",
        "- 節の番号は「章.節」（例：1.1）。章の番号は、章の ID ではなく本全体での並び順（下の一覧）。まとめ・演習なども節として番号を付ける",
        "- この部の章の番号："
        + "、".join(
            f"{chapter_id} は第 {number} 章"
            for chapter_id, number in chapter_numbers(outline).items()
            if any(
                chapter["id"] == chapter_id
                for part in outline.get("parts", [])
                if part.get("id") == part_id
                for chapter in part.get("chapters", [])
            )
        ),
        "- 合格の条件（acceptance）は、機械か検査役が確かめられる書き方にする（例：「節 2 で X の 3 つの違いを表にする」）",
        "- 構成の glossary と conventions に従う。ほかの部の章と範囲を重ねない",
        "## 要件書",
        dump(requirements),
        "## 本の構成",
        dump(outline),
    ]
    if previous:
        parts += ["## 前の周のこの部の細分化", dump(previous)]
    if feedback:
        parts += ["## 直すこと", dump(feedback)]
    parts.append("この部の細分化を JSON で返してください。")
    return "\n\n".join(parts)


def review_prompt(
    requirements: dict,
    outline: dict,
    details: list[dict],
    previous_errors: list[dict],
    round_number: int,
    still: Sequence[tuple[str, str, int]] = (),
    declared: Sequence[dict] = (),
) -> str:
    parts = [
        "あなたは技術書の計画レビューの役です。計画（本の構成と、部ごとの細分化）を、書いたエージェントとは別の目で検査します。",
        "## 誤り（errors）に入れるもの：直さないと実行フェーズで問題になるもの",
        "- 要件書との食い違い（扱う範囲の抜け、扱わない範囲を扱っている、分量が大きく違う）",
        "- 章と章の範囲の重なり、読む順と依存の矛盾",
        "- 執筆エージェントに渡せないほどあいまいな節・合格の条件",
        "- 事実として誤っている前提（製品の名前、バージョンなど。必要なら WebSearch で確かめる）",
        "- 要件書が使うことを求めている素材（公式のアイコンなど）が required_assets にない、入手先や手順が誤っている、使う章が抜けている",
        "## 一度に全部挙げる",
        "誤りを 1 つ見つけたら、同じ種類の誤りがほかにないかを、設計の全体で探し（範囲・説明・コード・問い・合格の条件）、見つけた場所を全部、この周の errors に入れる。1 つずつ挙げると、そのたびに設計を書き直すことになる。似た言葉でも、その場所では正しい書き方なら挙げない。",
        "## 誤りの target",
        "- 本の構成（部・章の分け方、順番、用語）を直す必要があるなら outline",
        "- 本全体の決まりを直す必要があるなら outline。location は conventions[番号]（先頭が 0）、問題には直す言葉を「」で引く",
        "- link=rate-percent は整数の出力、学習率、最後の x、固定動画の初期設定を照合し、不一致は設計で直す。",
        LISTING_REVIEW,
        INLINE_REVIEW,
        STAGE_REVIEW,
        "- 説明ごとにつまずきと学習目標を照合し、教材の選択理由・配置・代替表現で理解や実践を助けられるか検査する。教材の数や種類の多さでは決めない。不足は gap、部品の不具合は defect、設定誤りは configuration として material_findings に章の chapter_id とともに記録する。同じ不足には同じ need を使い、試した設定と版を残す。",
        MOTION_REVIEW
        + "\n"
        + ("\n".join(f"  - {c} {s} #{i}" for c, s, i in still) or "  - （なし）"),
        "- 部の中の細分化だけを直せばよいなら、その部の ID（p1 など）",
        "## 記録済みの未達",
        "担当が一度見直しても、今の部品では実現できないと記録したもの。今の部品で果たせる具体的な方法があるときだけ errors に入れる。同じ未達をもう一度書かない。",
        dump(list(declared)) if declared else "（なし）",
        "## 改善（improvements）",
        "合否に関わらない提案。好みの違いは誤りにしない。",
        f"## 計画の周：{round_number}",
        "## 要件書",
        dump(requirements),
        "## 本の構成",
        dump(outline),
        "## 部ごとの細分化",
        dump(details),
    ]
    if previous_errors:
        parts += [
            "## 前の周の誤り（直ったかを、まず確かめる）",
            dump(previous_errors),
            "前の周に誤りとしなかったことを、新しく誤りにするのは、本当に実行で問題になるときだけにしてください。前の周の誤りと同じ種類の残りは、この周にまとめて挙げます。",
        ]
    parts.append("判定を JSON で返してください。")
    return "\n\n".join(parts)
