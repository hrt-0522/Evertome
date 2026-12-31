"""実行フェーズの役に渡す指示。

教科書のループ（chapter-workflow・textbook-site・diagram-generator-html のスキル、
chapter-reviewer・citation-checker の定義）を、どの技術書にも使える形に移したもの。
役は設定ファイルを読まない（setting_sources なし）ので、要るものはすべてここで渡す。
"""

from typing import Any

from evertome.generation.application.checks import ChapterPlan
from evertome.generation.application.prompts import (
    ALIGN_FIXES,
    CHECK_FORM,
    CITATION_ERRORS,
    CITATION_IMPROVEMENTS,
    CONTENT_ERRORS,
    CONTENT_IMPROVEMENTS,
    FIGURE_RULES,
    INLINE_GUIDE,
    INLINE_REVIEW,
    LISTING_GUIDE,
    LISTING_REVIEW,
    PAGE_RULES,
    PRACTICE_PLACEMENT,
    REMOVED_FILES,
    REVIEW_KINDS,
    STYLE_RULES,
    book_context,
    code_rules,
    json_block,
)
from evertome.generation.application.stage_guide import (
    MOTION_CONTENT_REVIEW,
    STAGE_PICTURES,
    STAGE_REVIEW,
    STAGE_WRITING,
)
from evertome.generation.domain.design import TOC_MARKER, page_number
from evertome.generation.domain.layout import COVER_ID, figure_number, is_appendix

ROUNDS_NOTE = "1 回の試行は最大 {rounds} 周（書く → 検査 → 直す → 検査）。"


WRITER_STEPS = """## 手順

1. 前の周・前の試行の結果（上に書いた）があれば、それを最初に片づける。ないときは、設計書のこの章の節・図・コード・合格の条件を全部読む。この章の原稿が既にあれば（設計書の前のバージョンで書いたもの）、そこから今の設計書に合わせて直す。
2. 資料を集める：この章の根拠の資料から始め、公式のページを WebFetch で実際に開いて内容を確かめる。検索結果の抜粋だけで「確かめた」としない。開けない資料は使わないか、本文で二次情報だと明記する。
3. points の説明ごとに goal と reason に沿い、対応テンプレートだけを使う。practice がない場合だけ未対応の代替手順を本文で説明し、不足は material_findings の gap、部品の不具合は defect に記録する。新しい図はHTMLで描かない。practice のない旧設計で kinds がある場合だけ各項目の直後に <!--material:節ID:項目番号-->（例 <!--material:1.1:1-->、points の先頭が1）を1回置く。定義済み教材は自動で組み込まれる。kinds に editor がある説明では、印の前に、その欄で何を確かめるか、どの数を書き換えるかを本文に書く。link=rate-percent はコードを変える例と比較する損失を説明する。本文を書き、references.tsv を作る。設計書にない話で膨らませない。設計書の誤りに気づいたら、直せる範囲で筋の通るように書き、報告の plan_problems に書く。
4. 機械の検査を動かす：`{check_command}`。ページ・CSS・図の PNG を作り直し、問題を 1 行ずつ出す（2 つの検査役の判定は含まない）。問題がなくなるまで直す。{check_form}
5. 報告を返す（下の「返すもの」）。

### 前の周の指摘を直すとき

- 直すのは「誤り」だけ。改善の指摘は直さない（仕上げでまとめて扱う）。
- 直しは最小限にする。指摘と関係のない書き換えはしない（直しがほかの節に波及して、新しい誤りを生むのを防ぐ）。
- {align_fixes}
- 直したら、機械の検査を動かしてから終える。合否は、このあとに動く 2 つの検査役と関門が決める。""".replace(
    "{check_form}", CHECK_FORM
).replace("{align_fixes}", ALIGN_FIXES)


WRITER_RULES_TAIL = (
    """## やってはいけないこと

- 検査役を呼ぶこと。判定や進み具合のファイル（`write/` の下）、設計書（`design/`）、要件書（`requirements/`）を書き換えること（書き換えると、この周は無効になる）
- この章以外の原稿・図・コードを書き換えること
- 人に質問すること（答える人はいない。迷ったら判断し、報告の decisions に理由と一緒に残す）
- 利用枠や時間を理由に、資料の確認を省く・手順を飛ばすこと。足りなくなりそうなら、切りのよいところで止めて、どこまで終わったかを summary に書く

## 返すもの（構造化した出力）

- summary：この周にしたことの要約
- decisions：設計書や要件書で決まっておらず、自分で決めたことと、その理由
- ledger_candidates：この章で決めた、ほかの章でもぶれてはいけないこと（用語の書き方、定義、数値、製品のバージョン、API や関数の名前、命名の規則、表記）。台帳に既にあるものは書かない。avoid には、本文にそのまま出てはいけない揺れの文字列だけを書く（正しい書き方の一部になる文字列は書かない。機械の検査が本文から文字列で探すため）
- plan_problems：設計書の誤りに気づいたら、その内容
"""
    + REMOVED_FILES
)


COVER_RULES = """## 表紙の本文を書くとき（今回の対象は章ではない）

- 書くのは、本の目次のページ（`site/index.html`）で、本の題のすぐ下に載る本文。読者が最初に読むページ
- 置き場所は `manuscript/index/draft.html` と `manuscript/index/references.tsv`。図は `figures/fig-00-01_<名前>.html`（キャプションは「図 0-1」）
- 下の「この章の設計」の book（題・要約・部と章の並び・付録）と要件書から書く。全章の原稿（`manuscript/ch*/draft.html`）を読み、実際に書かれた内容と食い違わないようにする
- 節は 0.1〜0.3 の 3 つ。0.3 は見出しのあとに `{toc}` とだけ書く。目次はプログラムがここに部と章の一覧を差し込むので、自分で章の一覧を書かない
- 章の中身を先回りして説明しない。表紙は「何を・どの順で・何のために」と全体像だけを伝える
- 事実の主張をするなら、章と同じく出典を付ける（なければ、出典の要らない書き方にする）"""


APPENDIX_RULES = """## 付録を書くとき（今回の対象は章ではない）

- 付録は、章のあとに置く資料のページ。読者は要るときに引く。下の設計の scope に書いたことを、全部載せる
- 全章の原稿（`manuscript/ch*/draft.html`）とコード（`code/`）を先に読む。本文が「付録 {letter}」に任せたことに答え、本文と食い違わないようにする
- 見出しは {letter}.1 から始める（h2 は「{letter}.2　題」、h3 は「{letter}.2.1　題」、id は `s{letter}-2`）。{letter}.1 は設計にある使い方の節。そのあとの節は scope に合わせて自分で立てる
- 手順はそのまま実行できる順に、一覧は表で書く。動く図・練習問題・図は要らない
- 次の印だけの行を置くと、その位置にプログラムが一覧を差し込む。同じ一覧を自分で書かない：`<!--CODE-INDEX-->`（全章のコードのファイル）、`<!--ALL-REFERENCES-->`（全章の参考文献をまとめた一覧。置いたページの本文の出典 `{{{{キー}}}}` は、この一覧の番号につながる。章末の一覧は付かない）、`<!--GLOSSARY-->`（用語集）"""


def page_file(page_id: str) -> str:
    """組み上がったページの、本のフォルダからの相対パス（検査役が開く）。"""
    return "site/index.html" if page_id == COVER_ID else f"site/chapters/{page_id}.html"


def chapter_context(plan: ChapterPlan) -> str:
    return f"""## この章の設計（部「{plan.part["title"]}」）

{json_block(plan.chapter)}

### 細分化（節・図・コード・合格の条件）

{json_block(plan.detail)}"""


ASSET_RULES = """## 本の素材（assets/）

この本には、図で使える素材がある（人が置いたもの）。

- 図の HTML から `../assets/…` の相対パスで、`<img src="../assets/…" class="absolute left-[..px] top-[..px] h-[64px] w-[64px]" alt="…">` のように読む。本の外のファイルや URL は使わない。
- 素材の形・色・縦横の比率は変えない（切り抜く、回す、色を塗り替える、描き起こして似せる、をしない）。
- 使うファイルは Glob で探す（名前に何が入っているかは、下の README.md を見る）。
- 要件書や設計書が素材の使用を求めているなら、必ず素材を使う。似た記号で描いて代えない。

{summary}"""


def previous_section(previous: dict[str, Any]) -> str:
    """前の周・前の試行の結果。なければ空。"""
    lines = []
    if previous.get("reopen_reason"):
        lines.append(f"- この章を書き直す理由（いちばん先に対応する）：{previous['reopen_reason']}")
    if previous.get("note"):
        lines.append(f"- 前の試行の結果：{previous['note']}")
    for label, review in (
        ("内容の検査", previous.get("content")),
        ("出典の検査", previous.get("citations")),
    ):
        if not review:
            continue
        errors = review.get("errors", [])
        unfixed = [
            check for check in review.get("previous_error_checks", []) if not check.get("fixed")
        ]
        if errors or unfixed:
            lines.append(f"\n### {label}の誤り（直す）\n")
            lines += [
                f"- 〔{error['location']}〕{error['problem']}（根拠：{error['reason']}。直し方：{error['fix']}）"
                for error in errors
            ]
            lines += [
                f"- 〔直っていない〕{check['previous_error']}：{check['note']}" for check in unfixed
            ]
    lines += verify_lines(previous.get("verify"))
    if previous.get("gate_problems"):
        lines.append("\n### 機械の検査で残った問題（直す）\n")
        lines += [f"- {problem}" for problem in previous["gate_problems"]]
    if not lines:
        return ""
    return "## 前の周・前の試行の結果\n\n" + "\n".join(lines)


def verify_lines(report: dict[str, Any] | None) -> list[str]:
    """前の周のコードの検証の結果。出力のファイルから値を書き写すために渡す（#91）。"""
    if not report:
        return []
    lines = [
        "\n### コードの検証の結果（出力の値はここから書き写す。値を作らない）\n",
        f"- 環境：{report.get('environment', '')}",
    ]
    for run in report.get("runs", []):
        log = run.get("log") or "（保存なし）"
        lines.append(
            f"- `{run['command']}`：終了コード {run['exit_code']}。出力：`{log}`。{run['summary']}"
        )
    lines += [
        f"- 〔直す〕{problem['file']}（{problem['location']}）：{problem['problem']}"
        for problem in report.get("problems", [])
    ]
    return lines


def writer_prompt(
    requirements: dict[str, Any],
    design: dict[str, Any],
    plan: ChapterPlan,
    ledger_text: str,
    attempt: int,
    round_number: int,
    max_rounds: int,
    previous: dict[str, Any],
    check_command: str,
    assets: str = "",
    verified: bool = False,
) -> str:
    chapter_id = plan.chapter["id"]
    # 見出し・図のキャプションの番号は設計書の並び順、図のファイル名は ID の番号（#60）。表紙は 0（#80）
    number = page_number(design["outline"], chapter_id)
    file_number = figure_number(chapter_id)
    cover = chapter_id == COVER_ID
    style = requirements.get("style", "です・ます")
    return "\n\n".join(
        part
        for part in [
            f"あなたは「{design['outline']['title']}」を書くループの 1 回分の執筆役です。人は見ていません。質問しても答えは返ってきません。"
            f"\n\n今回の対象：{chapter_id}「{plan.chapter['title']}」。{attempt} 回目の試行の {round_number} 周目です。"
            + (
                "これは章ではなく、表紙の本文です（見出し・図のキャプションの番号は 0）。"
                if cover
                else f"これは章ではなく、付録 {number} です（見出しの番号は {number}.1 から）。"
                if is_appendix(chapter_id)
                else f"この章は第 {number} 章です（見出し・図のキャプションの番号は {number}。"
                f"{chapter_id} はファイル名にだけ使う）。"
            )
            + ROUNDS_NOTE.format(rounds=max_rounds)
            + "この回が終わると、ループが内容の検査役と出典の検査役を別のセッションとして動かし、関門が合否を決めます。",
            previous_section(previous),
            COVER_RULES.replace("{toc}", TOC_MARKER) if cover else "",
            APPENDIX_RULES.format(letter=number) if is_appendix(chapter_id) else "",
            chapter_context(plan),
            "## 決めごと台帳（ほかの章で決めたこと。必ず守る）\n\n"
            "ここにある正しい値で書き、「使ってはいけない言い方」は本文にも図にも書かない（機械の検査が止める）。\n"
            + LEDGER_FIRST
            + "\n\n"
            + ledger_text,
            book_context(requirements, design),
            LISTING_GUIDE,
            INLINE_GUIDE,
            STAGE_WRITING,
            PRACTICE_PLACEMENT,
            WRITER_STEPS.format(check_command=check_command),
            PAGE_RULES.format(chapter_id=chapter_id, number=number),
            "" if is_appendix(chapter_id) else FIGURE_RULES.format(number2=file_number),
            ASSET_RULES.format(summary=assets) if assets else "",
            code_rules(chapter_id, verified),
            STYLE_RULES.format(style=style),
            WRITER_RULES_TAIL,
        ]
        if part
    )


CONTENT_STEPS = """## 読むもの

1. 下の設計（この章の節・図・コード・合格の条件）と要件書、決めごと台帳
2. 原稿：`manuscript/{chapter_id}/draft.html`、`manuscript/{chapter_id}/references.tsv`
3. 組み上がったページ：`{page_file}`
4. 図：`figures/fig-{number2}-*.html` と、`site/images/fig-{number2}-*.png`（PNG は Read で開いて、画像として見る）
5. コード：`code/{chapter_id}/`（あれば）
{stage_pictures}
6. 比べるために、ほかの章の原稿（`manuscript/*/draft.html`）を必要なだけ

## 見ること

### 構成と内容
- 説明ごとにつまずきと学習目標を照合し、教材の選択理由・配置・代替表現で理解や実践を助けられるか検査する。教材の数や種類の多さでは決めない。不足は gap、部品の不具合は defect、設定誤りは configuration として material_findings に記録する。再検査では残っている不足も同じ need で記録する。
{motion_content_review}
- 設計書の節・図・コード・合格の条件が、本文に全部あるか。合格の条件の 1 つずつについて、満たしているかを確かめる
- 設計書にない話で膨らんでいないか。この章の範囲の外（out_of_scope）に踏み込んでいないか
- ほかの章や決めごと台帳と、言っていることや用語が食い違っていないか
- 事実の主張に出典 [n] が付いているか。意見が事実のように書かれていないか

### 文体
- 要件書の文体（{style}）か。1 文が長すぎないか（80 字程度まで）
- 見出しが内容を表す具体的な名詞句か（比喩・口語・抽象的な言い回しは不可）
- 「AI っぽさ」：太字の見出しを付けた箇条書きの連続、何でも三つに並べる、節の最後での言い直し、決まり文句、単調なリズム。段落で書けるところを箇条書きにしていないか

### 図
- gradient-v1 は初期の学習率と変更例を説明し、変更後も座標と数表が同じ更新を示すか確認する。
- link=rate-percent は出力の単位（%）、初期例と試した結果の違い、動画が初期例の解説であることを照合する。
- 自動生成の site/images/lesson-*.svg も本文と照合する。
- assets/ の素材（公式のアイコンなど）を使っているなら、形・色・比率を変えていないか。要件書や設計書が素材の使用を求めているのに、似た記号で描いていないか（していれば誤り）
- PNG を開いて、文字が線・枠に重なっていないか、はみ出していないか。要素が上や片側に寄って、大きな空白が残っていないか（そのせいで文字が読めないほど小さく見えるなら誤り、そうでなければ改善）
- 図とキャプションと本文が食い違っていないか。alt が図の言っていることを表しているか

### コード（ある場合）
- 名前が中身の分かるものか。本文とコードの動きが合っているか
- 名前を変える前のファイルなど、本文・設計書・ほかのコードのどれも使っていないファイルが `code/` に残っていないか（残っていれば、消すファイルを挙げて誤りにする）
- 実行したことを前提にした書き方（「出力は次のとおりです」）をしていないか

### 台帳の候補
- 下の「執筆の報告」の台帳の候補が、本文と合っているか。合っていなければ誤りにする（location は「台帳の候補」）"""


CITATION_STEPS = """## 手順

1. `manuscript/{chapter_id}/draft.html` から、`{{{{キー}}}}` が付いた文を全部抜き出す。`manuscript/{chapter_id}/references.tsv` でキーと URL を対応させる。組み上がったページ `{page_file}` も参考にしてよい。
2. URL ごとに、そのページを WebFetch で実際に開き、本文の主張がそこに書かれているかを確かめる。検索結果の抜粋だけで「確かめた」としない。
   - 主張が資料より強く言い切られていないか（資料は「〜のことが多い」なのに本文は「〜する」など）
   - 数字・日付・製品名・機能名・バージョンが資料と一致しているか
3. 開けないページは、WebSearch で同じ公式のページを探して開く。それでも開けなければ「確認できなかった」とし、推測で支えているとしない（誤りにする）。開けなかった URL と、確かめるべき項目もその誤りに書く。
4. 要件書の資料の方針が「事実の主張には必ず出典を付ける」と求めているときだけ、出典が付いていないのに事実を言い切っている文も挙げる（誤り）。方針がそう求めていなければ、出典のない主張は誤りにしない（でたらめな出典より、出典なしのほうがよい）。
5. 確かめた出典を、1 件ずつ checked_sources に入れる。1 件でも「支えていない」「確認できなかった」があれば、それを誤りにする。

用語や計算量の書き方が揃っているか、設計書の合格の条件を満たしているかは、内容の検査役が決めごと台帳と照らして見ます。あなたは誤りにしません。資料がどちらの書き方も支えているなら、書き方を変える指摘は出しません。"""


LEDGER_FIRST = """設計書（合格の条件・問い・図）と台帳が食い違うときは、台帳を先にします。台帳のほうがあとで決まり、ほかの章もそれに合わせているためです。本文は台帳に合わせ、設計書の側を直します（執筆役は plan_problems に書き、検査役は【設計】の指摘にする）。本文を設計書の古い書き方に戻すことは求めません。"""


REVIEW_TAIL = """## 返すもの（構造化した出力）

- scope：検査した範囲
- previous_error_checks：再検査のときだけ。前の周の誤りの 1 件ごとに、直ったか
- errors：誤り。重要な順。書き手がそのまま直せる具体さで（「文体が硬い」ではなく「2.3 節の 3 段落目の〜を〜に変える」）
- improvements：改善
- checked_sources：出典の検査だけが使う
- limitations：見ていない範囲や検査の限界の記録（合否に使わない）。合格に必要なのに確かめられなかったことは、ここではなく errors に入れる

あなたは本文を直しません。ファイルは何も書き換えないでください（書き換えると、この周は無効になります）。"""


EARLIER = """

### 前の試行での判定（参考）

このページは前にも検査しています。そのあと本文や設計が変わった所があるので、前の誤りが残っているかは自分で確かめます。
前に「改善」とした指摘や、前に誤りとしなかった所を、今回「誤り」にするときは、上の 1〜4 のどれに当たるかに加えて、前と何が違うか（変わった所か、前の見落としか）を reason に書きます。書けなければ「改善」に入れます。
前の自分の直し方のとおりに直っている所を誤りにするのは、前の指示が間違っていたときだけです。そのときは、前の指示のどこが間違いで、両方を満たす直し方は何かを fix に書きます。
線引きと指示が検査のたびに変わると、直しても合格に近づかないためです。

{review}"""


def target_section(chapter_id: str, recheck: dict[str, Any] | None) -> str:
    if recheck is None or "diff_path" not in recheck:
        first = f"## 今回の対象\n\n{chapter_id} の**初回の検査**です。章全体を検査してください（範囲を絞らない）。"
        return first + (EARLIER.format(review=json_block(recheck["previous"])) if recheck else "")
    return (
        f"## 今回の対象\n\n{chapter_id} の**再検査**です（上の「再検査のとき」に従う）。"
        f"書く役が変えた箇所の差分は `{recheck['diff_path']}` にあります。\n\n"
        f"### 前の周のあなたの判定\n\n{json_block(recheck['previous'])}"
    )


def content_review_prompt(
    requirements: dict[str, Any],
    design: dict[str, Any],
    plan: ChapterPlan,
    ledger_text: str,
    writer_report: dict[str, Any] | None,
    recheck: dict[str, Any] | None,
) -> str:
    chapter_id = plan.chapter["id"]
    return "\n\n".join(
        [
            f"あなたは「{design['outline']['title']}」の厳しめの査読者です。章を書いたのはあなたではありません。"
            "書き手は自分の仕事を甘く評価しがちです。あなたの役目は、読者や著者が読んだら指摘するであろう点を、先に見つけることです。",
            REVIEW_KINDS.format(
                error_examples=CONTENT_ERRORS, improvement_examples=CONTENT_IMPROVEMENTS
            ),
            LISTING_REVIEW,
            INLINE_REVIEW,
            STAGE_REVIEW,
            CONTENT_STEPS.format(
                chapter_id=chapter_id,
                motion_content_review=MOTION_CONTENT_REVIEW,
                stage_pictures=STAGE_PICTURES.format(chapter_id=chapter_id),
                number2=figure_number(chapter_id),
                page_file=page_file(chapter_id),
                style=requirements.get("style", "です・ます"),
            ),
            target_section(chapter_id, recheck),
            "## 執筆の報告（台帳の候補を含む）\n\n"
            + (json_block(writer_report) if writer_report else "（報告はありません）"),
            chapter_context(plan),
            "## 決めごと台帳\n\n" + LEDGER_FIRST + "\n\n" + ledger_text,
            book_context(requirements, design),
            REVIEW_TAIL,
        ]
    )


def citation_review_prompt(
    requirements: dict[str, Any],
    design: dict[str, Any],
    plan: ChapterPlan,
    recheck: dict[str, Any] | None,
) -> str:
    chapter_id = plan.chapter["id"]
    policy = requirements.get("sources_policy", "")
    return "\n\n".join(
        [
            f"あなたは「{design['outline']['title']}」の出典の検査役です。章を書いたのはあなたではありません。出典の問題は一件ずつ根拠・場所・直し方を書く。設計自体の問題のみ先頭に【設計】、全体構成なら【設計】【全体】、組立の不具合のみ【組立】を付ける。"
            "本文の主張と、そこに付いた出典が本当に対応しているかを、資料を実際に開いて確かめます。",
            f"## 要件書の資料の方針\n\n{policy or '（指定なし。公式の資料を優先する）'}",
            REVIEW_KINDS.format(
                error_examples=CITATION_ERRORS, improvement_examples=CITATION_IMPROVEMENTS
            ),
            CITATION_STEPS.format(chapter_id=chapter_id, page_file=page_file(chapter_id)),
            target_section(chapter_id, recheck),
            chapter_context(plan),
            REVIEW_TAIL,
        ]
    )


# ---- コードの検証役（#68） ----

VERIFY_RULES = """## 決まり

- **外のサービスにはつながない**。有料の API・クラウド・データベースのサーバー・ログインの要る CLI の操作は、本物に送らない。API キーを使わない・作らない・探さない。通信は、パッケージの置き場と、この本で許したデータの置き場（{domains}）にしか出られない
- **SDK は、通信の部分を作り物に差し替えて動かす**（モック）。たとえば Python なら httpx の `MockTransport`、`respx`、botocore の `Stubber`、`moto`。JavaScript・TypeScript なら `fetch` の差し替え。手元（localhost）に作り物のサーバーを立ててもよい。作り物が返す形は、SDK の型と公式の資料に合わせる
- 見るのは「コードが動くか、API・SDK・CLI の使い方（名前・引数・必須の項目・返り値の扱い）が正しいか」。モデルや外のサービスが何を答えるかは見ない
- **CLI** は、パッケージの置き場から入れて、`--help`・`--version`・サブコマンドの `--help` など手元で閉じる操作だけを動かし、本に書いたコマンドとオプションが今のバージョンにあるかを確かめる
- 動かすための環境（仮想環境・node_modules）、作り物、動かすためのスクリプトは `verify/` の下だけに置く（共有の環境は `verify/env/`、この章のものは `verify/{chapter_id}/`）
- **章のコード・本文・図は書き換えない**（直すのは執筆役）。コード例のせいで動かないときは、直さずに失敗として報告し、problems に場所と直し方を書く
- バージョンの指定：要件書の「扱う製品・バージョン」にバージョンがあれば、そのバージョンを入れる。なければ今のバージョンを入れ、environment にバージョンを書く
- 終了コードは、実際の値をそのまま書く（推測で 0 にしない）。動かせなかったコマンドも、そのときの終了コードで runs に入れる
- **出力はすべてファイルに残す**。コマンドごとに、標準出力と標準エラーを `verify/{chapter_id}/<コマンドの名前>.log` にそのまま保存し（例：`python … 2>&1 | tee verify/{chapter_id}/ch_summary.log`。終了コードは `set -o pipefail` で拾う）、runs の log にそのパスを書く。執筆役は、このファイルから出力例・表・図の値を書き写す。要約や丸めた値だけを残さない
- 章のコードは `verify/work/` を作業場所にして動かす（`cd verify/work && python ../../code/{chapter_id}/….py`）。コードが作るデータ・チェックポイント・JSON（学習曲線の値など）はそこにできる。前の章のコードが作ったファイルを読む章は、そこにあるものを使い、なければ前の章のスクリプトを先に動かす。図に使う値のファイル（JSON など）は `verify/{chapter_id}/` に写す
- **時間のかかるコマンドも最後まで動かす**（CPU での学習が数十分かかることもある）。Bash の timeout を長くして（最大 2 時間）待つ。時間を理由に、ステップ数や設定を本と変えて動かさない（値が本と合わなくなる）
- **前の周のログを上書きしない**。執筆役は前の周のログから値を写している。動かし直した出力は別の名前（`<コマンドの名前>_r<周>.log` など）で残し、runs の log にはそのパスを書く
- **実行時間・速さ（秒・ms・トークン/秒・何倍速いか）は、実行のたびに揺れる**。本文の値と今回の値の差が揺れの範囲（おおむね 2 割以内）なら、problems に入れない。損失・パラメータ数・生成した文字など、シードで決まる値が本文と違うときだけ problems に入れる。揺れの大きさは summary に書いてよい
- problems に入れるのは、執筆役が直さなければいけないことだけ。「誤りではない」「直さなくてよい」と自分で判断したことは、problems ではなく summary に書く（problems が 1 件でもあると関門で落ちる）
- **サンドボックスの通信の中継のせいで取得が途中で切れる**ことがある（`IncompleteRead` など）。同じ URL を curl で取ると完全に取れるなら、コードの誤りではない。curl で取った同じファイルをコードの取得の部分に差し替えて動かし（mocked にそう書く）、その run を runs に入れる。差し替えずに失敗した試しは summary に書き、runs には入れない"""

VERIFY_TAIL = """## 返すもの（構造化した出力）

- runs：動かしたコマンドごとに command・files（確かめた章のコード）・exit_code・mocked・summary・log（出力を保存したファイル）
- not_executable：動かすものではないファイル（データ・設定の例 など）と理由
- problems：執筆役に直してほしいこと（場所と直し方）
- environment：言語とバージョン、入れたパッケージとバージョン

関門は、下の「確かめるコード」がすべて runs か not_executable に入っていて、どの run も終了コードが 0 で、出力が verify/ の下に保存されているときだけ通します。"""


def verify_prompt(
    requirements: dict[str, Any],
    design: dict[str, Any],
    plan: ChapterPlan,
    files: list[str],
    domains: tuple[str, ...],
) -> str:
    chapter_id = plan.chapter["id"]
    platforms = requirements.get("platforms") or []
    return "\n\n".join(
        [
            f"あなたは「{design['outline']['title']}」のコードの検証役です。章を書いたのはあなたでは"
            "ありません。章のコード例を、サンドボックスの中で実際に動かし、動くこと・使い方が正しい"
            "ことを確かめます。Bash はサンドボックスの中だけで動きます。人は見ていません。",
            LISTING_REVIEW,
            json_block(plan.detail.get("listings") or []),
            VERIFY_RULES.format(domains="・".join(domains), chapter_id=chapter_id),
            "## 確かめるコード\n\n" + "\n".join(f"- `{file}`" for file in files),
            "## 手順\n\n"
            f"1. 本文（`manuscript/{chapter_id}/draft.html`）で、それぞれのコードが何をするものとして"
            "説明されているかを読む（本文の説明どおりに動くかも見る）\n"
            "2. 要る環境を `verify/env/` に用意する（もうあれば使い回す）\n"
            "3. コードごとに動かす。外のサービスを呼ぶものは、作り物に差し替えるスクリプトを"
            f"`verify/{chapter_id}/` に書いて、そこから動かす\n"
            "4. CLI のコマンドは、`--help` などで、本に書いたコマンドとオプションがあるかを確かめる\n"
            "5. 結果を返す",
            "## 扱う製品・バージョン（要件書）\n\n"
            + ("\n".join(f"- {item}" for item in platforms) if platforms else "（指定なし）"),
            chapter_context(plan),
            VERIFY_TAIL,
        ]
    )
