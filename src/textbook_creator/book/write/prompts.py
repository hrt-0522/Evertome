"""実行フェーズの役に渡す指示。

教科書のループ（chapter-workflow・textbook-site・diagram-generator-html のスキル、
chapter-reviewer・citation-checker の定義）を、どの技術書にも使える形に移したもの。
役は設定ファイルを読まない（setting_sources なし）ので、要るものはすべてここで渡す。
"""

import json
from typing import Any

from textbook_creator.book.write.check import ChapterPlan

ROUNDS_NOTE = "1 回の試行は最大 {rounds} 周（書く → 検査 → 直す → 検査）。"

PAGE_RULES = """## 本文の HTML の書き方（ページの部品）

- `manuscript/{chapter_id}/draft.html` に、本文だけの HTML の断片を書く。`<html>`・`<head>`・`<body>`・`<h1>` は書かない（章の題・左の目次・参考文献の一覧・前後の章へのリンクは、プログラムがページを組むときに付ける）。
- 見出しは h2（節）と h3（項）だけで、すべてに番号を付ける（「まとめ」「演習」なども）。設計書の節ごとに h2 を 1 つ置き、`<h2 id="s{number}-…">{{節の番号}}　{{題}}</h2>` のように、節の番号と全角の空白で始める（例：`<h2 id="s1-2">1.2　変化と安定</h2>`）。h3 は「1.2.1　…」。
- 見出し・段落・箇条書き・表・コードの基本の見た目は、テーマが付ける（クラスを書かなくてよい）。それ以外の見た目は Tailwind のクラスで付ける。`<style>`・`<script>`・外の CSS や画像（CDN）は使わない。背景は白だけで、`dark:` は書かない。
- 文字の大きさは 5 段階だけ：章の題 32px（自動）、h2 は 22px、h3 は 19px、本文 17px（行間 1.9）、キャプション・表の中身・注記は 14px。`text-[22px]` のように書き、ほかの値（13px、15px など）を使わない。
- 図：`<figure><img src="../images/fig-NN-MM_name.png" width="1280" height="720" alt="図が言っていること"><figcaption><b>図 N-M：題。</b>図の読み方や補足の説明</figcaption></figure>`。枠・余白・キャプションの見た目はテーマが付けるので、クラスは書かない。図 1 枚にキャプション 1 つ。alt は空にしない。
- 表：画像にせず HTML の `<table>` で書き、`<caption>` を付ける。横にはみ出すなら `<div class="overflow-x-auto">` で包む。
- コード：`<pre class="overflow-x-auto rounded bg-paper p-4 text-[14px]"><code>…</code></pre>`。`<`・`>`・`&` は文字参照にする。
- 出典：事実の主張のあとに `{{{{キー}}}}` と書く（例：`…と定義しています{{{{AWS-DEVOPS}}}}。`）。キーは英大文字・数字・ハイフン。プログラムが本文の初出順に [n] を振り、章の終わりに参考文献の一覧を作る。本文に参考文献・参考資料の節や一覧は書かない（設計書が求めていても書かない。二重になる）。
- 参考文献は `manuscript/{chapter_id}/references.tsv` に並べる。1 行目は見出し行 `キー	題	発行元と日付	URL	確認日	補足`、2 行目から資料 1 つを 1 行で、タブ区切り。URL が複数ならスペースで区切る。確認日は実際に開いて確かめた日（YYYY-MM-DD）。同じ資料は、ほかの章と同じキー・同じ URL にする（ほかの章の references.tsv を見て合わせる）。
- 生成されたページに見える定番の飾りを「何となく」使わない：字間を広げた小さなラベル（`tracking-wider`）、中黒でつないだメタ情報（「A ・ B」）、リンクの後ろの「→」、何でも同じ角丸と影のカード、グラデーション、順番でないものに振る 01／02／03。"""

FIGURE_RULES = """## 図の描き方（HTML ＋ Tailwind → PNG）

- `figures/fig-{number2}-MM_<英小文字とハイフンの名前>.html` に 1 枚ずつ書く（例：`figures/fig-{number2}-01_overview.html`）。MM は章の中の図の番号（2 桁）。PNG は `site/images/` に同じ名前でできる。
- 土台：`<!doctype html><html lang="ja"><head><meta charset="utf-8"><link rel="stylesheet" href="../site/assets/book.css"></head>` と `<body class="m-0 h-[720px] w-[1280px] overflow-hidden bg-white font-sans text-ink">`。中に `<div class="relative h-[720px] w-[1280px]" role="img" aria-label="図が言っていること">` を置き、要素は絶対配置（`absolute left-[..px] top-[..px]`）で並べる。CSS はこの 1 つだけを読む（CDN は使わない）。`<style>`・`<script>` は書かない。
- 部品：構成要素は `node-main`（主役）、`node-sub`（副）、`node-data`（データ・設定）、`node-person`（人・承認）、`node-external`（外部・既存のもの）、`node-extra`（5 つで足りないときの 6 つ目の意味。図の凡例かキャプションで意味を書く）、`node-plain`（全体にかかわるもの）。注記は `note`、章番号の札は `ch-badge`。色は意味で選び、同じ意味には同じ色を使う。
- 矢印・境界線など HTML で描きにくいものだけ、`<svg class="absolute inset-0" width="1280" height="720" viewBox="0 0 1280 720" aria-hidden="true">` を 1 枚重ねて描く。線の文法：実線＝制御・流れ、破線（`stroke-dasharray="7 5"`）＝データ、点線（`stroke-dasharray="2 6"`）＝イベント。矢印にはできるだけラベルを付ける。
- 1280×720 の全体を使う。要素を上や片側に寄せて、大きな空白を残さない（ページでは幅 900px ほどに縮むので、空白が多いと文字が小さく見える）。
- 文字は 14px（注記）・16px（ラベル）・18px（見出し）の 3 段階だけ。図の中は体言止め・句点なし。説明はキャプションに書く。事実の主張を図に書くなら、キャプションに出典を付ける。
- 書いたら機械の検査を動かして PNG を作り、PNG を Read で開いて目で確かめる（文字が線や枠に重なっていないか、はみ出していないか）。直したら、もう一度動かして確かめる。"""

CODE_RULES = """## コード（設計書にコードがある章だけ）

- `code/{chapter_id}/` に置く。変数名・関数名は中身が分かる名前にする（1 文字や略語にしない）。
- コードは実行しない（あなたには実行する道具がない）。`code/{chapter_id}/RUN_LOG.md` に「未実行」と書き、確かめる人のための手順（要る環境、動かすコマンド、期待する結果の目安）を残す。
- 本文では、実行結果を見たような書き方（「出力は次のとおりです」など）をしない。
- API の呼び出し方（引数の名前、戻り値の形）は、公式のドキュメントを開いて確かめてから書き、版と確認日を本文か RUN_LOG.md に添える。"""

STYLE_RULES = """## 文体

- 要件書の文体（{style}）で書く。1 文はおおむね 80 字まで。
- 見出しは内容を表す具体的な名詞句にする。比喩・口語・抽象的な言い回し（「地図」「落とし穴」「歩き方」「骨格」など）にしない。
- 段落で書けるところを箇条書きにしない。太字の見出しを付けた箇条書きを続けない。
- 「AI っぽさ」を避ける：何でも三つに並べる、節の最後で内容を言い直してまとめる、「ここで重要なのは」「さまざまな」「〜を実現します」などの決まり文句、同じ長さの文が続く単調なリズム。
- 各社や各製品の説明を並べるだけの比較の節や表は作らない。論点を裏付ける例として「〇〇は〜としています」と引くのはよい。
- 自分の意見を事実のように書かない（意見なら「筆者の見解では」）。事実の主張には出典を付ける。"""

WRITER_STEPS = """## 手順

1. 前の周・前の試行の結果（上に書いた）があれば、それを最初に片づける。ないときは、設計書のこの章の節・図・コード・合格の条件を全部読む。この章の原稿が既にあれば（設計書の前の版で書いたもの）、そこから今の設計書に合わせて直す。
2. 資料を集める：この章の根拠の資料から始め、公式のページを WebFetch で実際に開いて内容を確かめる。検索結果の抜粋だけで「確かめた」としない。開けない資料は使わないか、本文で二次情報だと明記する。
3. 図を描き、本文を書き、references.tsv を作る。設計書にない話で膨らませない。設計書の誤りに気づいたら、直せる範囲で筋の通るように書き、報告の plan_problems に書く。
4. 機械の検査を動かす：`{check_command}`。ページ・CSS・図の PNG を作り直し、問題を 1 行ずつ出す（2 つの検査役の判定は含まない）。問題がなくなるまで直す。
5. 報告を返す（下の「返すもの」）。

### 前の周の指摘を直すとき

- 直すのは「誤り」だけ。改善の指摘は直さない（仕上げでまとめて扱う）。
- 直しは最小限にする。指摘の箇所だけを変え、ついでの書き換えはしない（直しがほかの節に波及して、新しい誤りを生むのを防ぐ）。
- 直したら、機械の検査を動かしてから終える。合否は、このあとに動く 2 つの検査役と関門が決める。"""

WRITER_RULES_TAIL = """## やってはいけないこと

- 検査役を呼ぶこと。判定や進み具合のファイル（`write/` の下）、設計書（`design/`）、要件書（`requirements/`）を書き換えること（書き換えると、この周は無効になる）
- この章以外の原稿・図・コードを書き換えること
- 人に質問すること（答える人はいない。迷ったら判断し、報告の decisions に理由と一緒に残す）
- 利用枠や時間を理由に、資料の確認を省く・手順を飛ばすこと。足りなくなりそうなら、切りのよいところで止めて、どこまで終わったかを summary に書く

## 返すもの（構造化した出力）

- summary：この周にしたことの要約
- decisions：設計書や要件書で決まっておらず、自分で決めたことと、その理由
- ledger_candidates：この章で決めた、ほかの章でもぶれてはいけないこと（用語の書き方、定義、数値、製品のバージョン、API や関数の名前、命名の規則、表記）。台帳に既にあるものは書かない。avoid には、本文にそのまま出てはいけない揺れの文字列だけを書く（正しい書き方の一部になる文字列は書かない。機械の検査が本文から文字列で探すため）
- plan_problems：設計書の誤りに気づいたら、その内容"""


def json_block(data: Any) -> str:
    return "```json\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n```"


def book_context(requirements: dict[str, Any], design: dict[str, Any]) -> str:
    outline = design["outline"]
    chapters = [
        {"id": chapter["id"], "title": chapter["title"], "scope": chapter["scope"]}
        for part in outline["parts"]
        for chapter in part["chapters"]
    ]
    return f"""## 要件書

{json_block(requirements)}

## 本の構成（設計書 {design.get("version_name", "")}）

題：{outline["title"]}
流れ：{outline["summary"]}

{json_block(chapters)}"""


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
        lines.append(
            f"- この章をやり直しに戻した理由（いちばん先に対応する）：{previous['reopen_reason']}"
        )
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
    if previous.get("gate_problems"):
        lines.append("\n### 機械の検査で残った問題（直す）\n")
        lines += [f"- {problem}" for problem in previous["gate_problems"]]
    if not lines:
        return ""
    return "## 前の周・前の試行の結果\n\n" + "\n".join(lines)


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
) -> str:
    chapter_id = plan.chapter["id"]
    number = chapter_id.removeprefix("ch")
    style = requirements.get("style", "です・ます")
    return "\n\n".join(
        part
        for part in [
            f"あなたは「{design['outline']['title']}」を書くループの 1 回分の執筆役です。人は見ていません。質問しても答えは返ってきません。"
            f"\n\n今回の対象：{chapter_id}「{plan.chapter['title']}」。{attempt} 回目の試行の {round_number} 周目です。"
            + ROUNDS_NOTE.format(rounds=max_rounds)
            + "この回が終わると、ループが内容の検査役と出典の検査役を別のセッションとして動かし、関門が合否を決めます。",
            previous_section(previous),
            chapter_context(plan),
            "## 決めごと台帳（ほかの章で決めたこと。必ず守る）\n\n"
            "ここにある正しい値で書き、「使ってはいけない言い方」は本文にも図にも書かない（機械の検査が止める）。\n\n"
            + ledger_text,
            book_context(requirements, design),
            WRITER_STEPS.format(check_command=check_command),
            PAGE_RULES.format(
                chapter_id=chapter_id, number=int(number) if number.isdigit() else number
            ),
            FIGURE_RULES.format(number2=number),
            ASSET_RULES.format(summary=assets) if assets else "",
            CODE_RULES.format(chapter_id=chapter_id),
            STYLE_RULES.format(style=style),
            WRITER_RULES_TAIL,
        ]
        if part
    )


REVIEW_KINDS = """## 指摘の 2 つの区分

指摘は必ず「誤り」か「改善」に分けます。合否は「誤り」だけで決まり、あなたは合否を決めません（誤りが 0 件で、前の周の誤りがすべて直っていれば、ループが合格にします）。

**誤り（合格を止める）**：直さないと、読者に誤ったことを伝える、または読者が試して失敗するもの。
{error_examples}

**改善（合格を止めない。仕上げでまとめて扱う）**：誤りではないが、直すと良くなるもの。
{improvement_examples}

迷ったら、読者が誤解するかどうかで決めます。誤解しうるなら「誤り」です。誤りを改善に格下げしないでください。

## 再検査のとき

前の周の判定があり、下で「再検査」と言っているときは、範囲を次の 2 つに絞ります。毎回章全体を見直すと、直すたびに別の箇所の指摘が出て、合否が収束しないためです。

1. **前の周の誤りが直ったか**：前の周の誤りを 1 件ずつ確かめ、previous_error_checks に「直った／直っていない」を入れる。直っていなければ、errors にも入れる。
2. **書く役が変えた箇所が、新しい誤りを生んでいないか**：差分（changes.diff）に出ている変更と、その前後の文脈・関係する図やコードだけを見る。

この 2 つの外で新しく気づいたことは、どれほど重要に見えても誤りにせず、improvements に found_outside_scope: true で入れます。前の周に「改善」とした指摘を、再検査で「誤り」に上げてはいけません。"""

CONTENT_ERRORS = """- 事実の誤り。資料が支えていない主張、言い過ぎ、古い情報
- 本文・図・表・コード・キャプション・alt のあいだの食い違い
- 章の中、またはほかの章・決めごと台帳との矛盾（用語・数値・バージョン・名前の揺れ）
- 読者が誤解する説明、書いてあるとおりにすると失敗する手順やコード
- 設計書のこの章の節・図・コード・合格の条件の欠け。設計書にない話での膨らみ
- 出典のない事実の主張、意見を事実として書いている箇所
- 執筆の報告にある台帳の候補が、本文と合っていない（本文と違う値、本文にない決めごと）"""

CONTENT_IMPROVEMENTS = """- 段落の分け方、文の長さ、言い回し、語順
- 表記の揺れのうち、意味を取り違えないもの（台帳にあるものは誤り）
- 構成や説明の順番の好み、説明の補強、図の見やすさ（誤解を生まない範囲）"""

CITATION_ERRORS = """- 資料が主張を支えていない、言い過ぎ、資料にない数値・日付・製品名・機能名
- 引用元の取り違え、URL・確認日の欠け
- 開けない資料を、確かめた記録なしに根拠にしている
- 「各社とも」「複数の」と書いたのに、その数の資料が付いていない
- 出典が付いていないのに事実を言い切っている文"""

CITATION_IMPROVEMENTS = """- より適した資料の提案、補足すると親切な情報、表記の整え方"""

CONTENT_STEPS = """## 読むもの

1. 下の設計（この章の節・図・コード・合格の条件）と要件書、決めごと台帳
2. 原稿：`manuscript/{chapter_id}/draft.html`、`manuscript/{chapter_id}/references.tsv`
3. 組み上がったページ：`site/chapters/{chapter_id}.html`
4. 図：`figures/fig-{number2}-*.html` と、`site/images/fig-{number2}-*.png`（PNG は Read で開いて、画像として見る）
5. コード：`code/{chapter_id}/`（あれば）
6. 比べるために、ほかの章の原稿（`manuscript/*/draft.html`）を必要なだけ

## 見ること

### 構成と内容
- 設計書の節・図・コード・合格の条件が、本文に全部あるか。合格の条件の 1 つずつについて、満たしているかを確かめる
- 設計書にない話で膨らんでいないか。この章の範囲の外（out_of_scope）に踏み込んでいないか
- ほかの章や決めごと台帳と、言っていることや用語が食い違っていないか
- 事実の主張に出典 [n] が付いているか。意見が事実のように書かれていないか

### 文体
- 要件書の文体（{style}）か。1 文が長すぎないか（80 字程度まで）
- 見出しが内容を表す具体的な名詞句か（比喩・口語・抽象的な言い回しは不可）
- 「AI っぽさ」：太字の見出しを付けた箇条書きの連続、何でも三つに並べる、節の最後での言い直し、決まり文句、単調なリズム。段落で書けるところを箇条書きにしていないか

### 図
- assets/ の素材（公式のアイコンなど）を使っているなら、形・色・比率を変えていないか。要件書や設計書が素材の使用を求めているのに、似た記号で描いていないか（していれば誤り）
- PNG を開いて、文字が線・枠に重なっていないか、はみ出していないか。要素が上や片側に寄って、大きな空白が残っていないか（そのせいで文字が読めないほど小さく見えるなら誤り、そうでなければ改善）
- 図とキャプションと本文が食い違っていないか。alt が図の言っていることを表しているか

### コード（ある場合）
- 名前が中身の分かるものか。本文とコードの動きが合っているか
- 実行したことを前提にした書き方（「出力は次のとおりです」）をしていないか

### 台帳の候補
- 下の「執筆の報告」の台帳の候補が、本文と合っているか。合っていなければ誤りにする（location は「台帳の候補」）"""

CITATION_STEPS = """## 手順

1. `manuscript/{chapter_id}/draft.html` から、`{{{{キー}}}}` が付いた文を全部抜き出す。`manuscript/{chapter_id}/references.tsv` でキーと URL を対応させる。組み上がったページ `site/chapters/{chapter_id}.html` も参考にしてよい。
2. URL ごとに、そのページを WebFetch で実際に開き、本文の主張がそこに書かれているかを確かめる。検索結果の抜粋だけで「確かめた」としない。
   - 主張が資料より強く言い切られていないか（資料は「〜のことが多い」なのに本文は「〜する」など）
   - 数字・日付・製品名・機能名・バージョンが資料と一致しているか
3. 開けないページは、WebSearch で同じ公式のページを探して開く。それでも開けなければ「確認できなかった」とし、推測で支えているとしない（誤りにする）。開けなかった URL と、確かめるべき項目を limitations に書く。
4. 出典が付いていないのに事実を言い切っている文も、見つけたら挙げる。
5. 確かめた出典を、1 件ずつ checked_sources に入れる。1 件でも「支えていない」「確認できなかった」があれば、それを誤りにする。"""

REVIEW_TAIL = """## 返すもの（構造化した出力）

- scope：検査した範囲
- previous_error_checks：再検査のときだけ。前の周の誤りの 1 件ごとに、直ったか
- errors：誤り。重要な順。書き手がそのまま直せる具体さで（「文体が硬い」ではなく「2.3 節の 3 段落目の〜を〜に変える」）
- improvements：改善
- checked_sources：出典の検査だけが使う
- limitations：確かめられなかったこと

あなたは本文を直しません。ファイルは何も書き換えないでください（書き換えると、この周は無効になります）。"""


def target_section(chapter_id: str, recheck: dict[str, Any] | None) -> str:
    if recheck is None:
        return f"## 今回の対象\n\n{chapter_id} の**初回の検査**です。章全体を検査してください（範囲を絞らない）。"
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
            CONTENT_STEPS.format(
                chapter_id=chapter_id,
                number2=chapter_id.removeprefix("ch"),
                style=requirements.get("style", "です・ます"),
            ),
            target_section(chapter_id, recheck),
            "## 執筆の報告（台帳の候補を含む）\n\n"
            + (json_block(writer_report) if writer_report else "（報告はありません）"),
            chapter_context(plan),
            "## 決めごと台帳\n\n" + ledger_text,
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
            f"あなたは「{design['outline']['title']}」の出典の検査役です。章を書いたのはあなたではありません。"
            "本文の主張と、そこに付いた出典が本当に対応しているかを、資料を実際に開いて確かめます。",
            f"## 要件書の資料の方針\n\n{policy or '（指定なし。公式の資料を優先する）'}",
            REVIEW_KINDS.format(
                error_examples=CITATION_ERRORS, improvement_examples=CITATION_IMPROVEMENTS
            ),
            CITATION_STEPS.format(chapter_id=chapter_id),
            target_section(chapter_id, recheck),
            chapter_context(plan),
            REVIEW_TAIL,
        ]
    )
