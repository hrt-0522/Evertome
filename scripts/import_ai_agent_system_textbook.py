"""「AIエージェントシステムの教科書」（教科書のループで書いた本）を、books/ の 1 冊として取り込む。

一度だけ使う取り込みの道具。元のフォルダは読むだけで、何も書き換えない。

- 原稿は Textbook Creator の形（本文だけの断片）に変える。ページの枠・章の頭・参考文献の節・
  前後のリンクは外し、色の名前はテーマの名前に置き換える（llm → extra、harness → main など）
- 付録 A〜D は設計書の appendices に、表紙の本文は manuscript/index/ に置く
- 図は Textbook Creator の CSS（../site/assets/book.css）と素材（../assets/aws-icons/）を読むように直す
- site/ は写さない。Textbook Creator の書き出しで作る（--build で、ページ・CSS・図の PNG まで作る）
- 要件書は guide/00・01 の決定事項から、設計書は guide/03 の目次・各章の design.md・本文の見出しから作る
- 進み具合は、元のループの状態（loop/chapters.json）をそのまま写す（合格 → 合格、要確認 → 要確認）

使い方（textbook_creator のフォルダで）：
    uv run python scripts/import_ai_agent_system_textbook.py \\
        --source ~/Private/Tech/Book/AI_Agent_System_Textbook --build
"""

import argparse
import html
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from textbook_creator.book.library import DEFAULT_BOOKS_DIR
from textbook_creator.book.plan.check import check_outline, check_part
from textbook_creator.book.plan.design import (
    AppendixPlan,
    Artifact,
    ChapterDetail,
    ChapterPlan,
    Outline,
    PartDetail,
    PartPlan,
    SectionPlan,
    Term,
)
from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.requirements import IntakeStore
from textbook_creator.book.requirements.spec import SCHEMA, validate
from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write.ledger import Ledger, initial_entries
from textbook_creator.book.write.nodes import build_progress
from textbook_creator.book.write.render import BrowserRenderer
from textbook_creator.book.write.site import INDEX_ID, TOC_MARKER, build_all_pages
from textbook_creator.book.write.store import WriteStore
from textbook_creator.engine.io import now_iso, write_json_atomic

BOOK_FOLDER = "AI_Agent_System_Textbook"
BOOK_TITLE = "AI エージェントシステムの教科書"
IMPORTED_NOTE = (
    "取り込み元の教科書のループで、機械の検査と 2 つの検査役に合格（人はまだ読んでいない）"
)
SKIPPED_NAMES = shutil.ignore_patterns("__pycache__", ".ruff_cache", ".pytest_cache", ".DS_Store")

# 要件書：guide/00_プロジェクト指示.md と guide/01_編集方針.md の決定事項を、要件書の項目に当てはめたもの
REQUIREMENTS: dict[str, Any] = {
    "title": BOOK_TITLE,
    "theme": (
        "AI エージェントシステムを、全体像 → 個々の技術 → 既存システムへの組み込み、の順に解説する教科書。"
        "エージェントは単体ではシステムにならず、既存の業務システム・データ・ID 基盤・業務フローに"
        "組み込まれて初めて価値を出す、という前提で書く。"
    ),
    "audience": (
        "中級エンジニア（Python が書け、LLM API を一度は呼んだことがあり、AWS の基本的なサービス"
        "（Lambda、API Gateway、S3、DynamoDB、IAM など）を知っている）。"
        "まだできないのは、エージェントを体系立てて設計すること、パターンの使い分け、評価・運用、"
        "既存システムへの組み込み。"
    ),
    "prerequisites": (
        "前提として説明しない：Python の文法、HTTP/JSON の基礎、API キーの取得方法、AWS の基本サービスの概要。"
        "軽く復習する：トークン、コンテキストウィンドウ、システムプロンプト。"
    ),
    "goals": [
        "AI エージェントシステムの構成要素とエンジニアリングの層（Prompt → Context → Harness → Loop → Graph）を説明できる",
        "Anthropic API を直接呼んで、エージェントのループと最小の評価を実装できる",
        "コンテキスト・検索（RAG）・メモリ・スキル・ツールと MCP・権限と承認を設計できる",
        "内側と外側のループ、評価、オーケストレーションとマルチエージェント、A2A を使い分けられる",
        "Amazon Bedrock と Amazon Bedrock AgentCore を使って、既存システムに組み込んで本番で動かせる",
    ],
    "in_scope": [
        "第 I 部 全体像：定義、構成要素、エンジニアリングの層、最小のループと評価",
        "第 II 部 プロンプトとコンテキスト：コンテキスト、検索（RAG）、メモリ、スキル",
        "第 III 部 ハーネス：ハーネス、ツールと MCP、コード実行、権限と承認",
        "第 IV 部 ループ：内側のループ、外側のループ、評価",
        "第 V 部 グラフ：オーケストレーション、マルチエージェント、A2A",
        "第 VI 部 既存システムに組み込む（AWS 前提）：移行、統合パターン、ID、セキュリティ、可観測性、運用",
        "第 VII 部 ユースケース集（AWS 前提）：6 件",
        "付録：開発環境の準備、完全なソースコード、用語集、参考文献一覧",
    ],
    "out_of_scope": [
        "エージェントのフレームワークを使った実装（第 I〜V 部。Claude Agent SDK は第 9 章で比較対象として軽く触れるだけ）",
        "各社の製品を並べた比較（各社の資料は論点の例として引く）",
    ],
    "volume": "7 部・30 章＋付録 4 本",
    "format": (
        "HTML + Tailwind CSS の Web の教科書。図を主役にし、仕組みはコード、構成・責務・流れはアーキテクチャ図、"
        "設定は抜粋で説明する。図は HTML + Tailwind で 1280×720 に描いて PNG にし、概念図は本書独自の配色、"
        "AWS 構成図は AWS 公式アイコンを使う。図には章番号の札を付ける"
    ),
    "style": "です・ます",
    "sources_policy": (
        "事実の主張は Anthropic・OpenAI・AWS・Google・Microsoft の公式資料、または MCP・A2A・OpenTelemetry など"
        "の仕様の原文を根拠にする。公式ページを実際に開いて確認する。裏付けが取れない主張は削るか「筆者の見解」"
        "と明記する。本文の文末に章内通し番号の [n]、章末に番号・タイトル・発行元・公開日・URL・確認日"
    ),
    "platforms": [
        "第 I〜V 部：ローカルの Python から Anthropic Python SDK で Anthropic API を直接呼ぶ",
        "第 VI〜VII 部：Amazon Bedrock（モデル）と Amazon Bedrock AgentCore（Runtime を基本に、"
        "Gateway・Identity・Memory・Observability など）",
    ],
    "done_definition": (
        "全章が機械の検査と 2 つの検査役（内容・文体、出典）に合格し、載せるコードの実行確認が済み、"
        "筆者が通して読んで確認したとき"
    ),
    "constraints": [
        "見出しは内容を表す具体的な名詞句にし、すべてに項番を付ける（まとめ・演習・参考文献も含む）",
        "モデル名・モデル ID・仕様の版・AWS のサービスや機能など変わりうる情報には確認日を付ける",
        "AWS 上で動かすものには費用の目安と後片付けの手順を添える",
        "載せるコードは執筆中は実行せず「未実行」とし、公開前に筆者がまとめて実行確認する",
        "評価とセキュリティは全章を通すテーマにする（各章にコラムを置く）",
    ],
}

PART_HEADING = re.compile(r"^## (第 [IVX]+ 部)　(.+)$")
CHAPTER_ROW = re.compile(r"^\| (\d+) \| ")
SECTION_HEADING = re.compile(r'<h2 id="s\d+-\d+"[^>]*>\s*(\d+\.\d+)[\s　]+(.*?)\s*</h2>', re.S)
SUBSECTION_HEADING = re.compile(r"<h3\b[^>]*>\s*(\d+\.\d+\.\d+)[\s　]+(.*?)\s*</h3>", re.S)
TAGS = re.compile(r"<[^>]+>")
FIGURE_BLOCK = re.compile(r"<figure\b.*?</figure>", re.S)
FIGURE_IMAGE = re.compile(r'src="\.\./images/(fig-\d{2}-\d{2})_[^"]*\.png"')
FIGURE_CAPTION = re.compile(r"<figcaption\b[^>]*>(.*?)</figcaption>", re.S)
LISTING_CAPTION = re.compile(r"リスト (\d+)-(\d+)[：:]\s*([^<]+)")
SOURCE_LABEL = "~/Private/Tech/Book/AI_Agent_System_Textbook"
APPENDIX_IDS = ["appA", "appB", "appC", "appD"]
ICONS_ASSET = "aws-icons"

# 元の色の名前 → Textbook Creator のテーマの色の名前（色の値はどれも同じ）
COLOR_NAMES = {
    "llm": "extra",
    "harness": "main",
    "tool": "sub",
    "memory": "data",
    "human": "person",
    "env": "external",
}
CLASS_ATTRIBUTE = re.compile(r'class="([^"]*)"')
COLOR_CLASS = re.compile(r"^((?:[a-z-]+:)*)([a-z0-9-]*-)(" + "|".join(COLOR_NAMES) + r")(-soft)?$")
HEADER_BLOCK = re.compile(r"<header\b[^>]*>(.*?)</header>", re.S)
MAIN_BLOCK = re.compile(r"<main>(.*)</main>", re.S)
FOOTER_BLOCK = re.compile(r"<footer\b[^>]*>(.*?)</footer>", re.S)
TITLE_HEADING = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.S)
REFERENCES_SECTION = re.compile(
    r"<h2\b[^>]*>[^<]*参考文献</h2>\s*<ol\b[^>]*>\s*<!--REFS-->\s*</ol>", re.S
)
PAGE_LINKS = re.compile(r"<nav\b[^>]*>.*?</nav>", re.S)


def plain_text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAGS.sub("", fragment))).strip()


def table_rows(markdown: str, heading: str) -> list[list[str]]:
    """「## 見出し」の下の最初の表の行（見出しの行と区切りの行は除く）。"""
    lines = markdown.splitlines()
    try:
        start = next(index for index, line in enumerate(lines) if line.strip() == heading)
    except StopIteration:
        return []
    rows: list[list[str]] = []
    for line in lines[start + 1 :]:
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            if rows:
                break
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if set("".join(cells)) <= set("-: "):
            continue
        rows.append(cells)
    return rows[1:]


def read_table_of_contents(source: Path) -> list[dict[str, Any]]:
    """guide/03 の目次から、部と章（番号・題・内容・資料）を読む。"""
    text = (source / "guide" / "03_目次と進捗.md").read_text(encoding="utf-8")
    parts: list[dict[str, Any]] = []
    for line in text.splitlines():
        part_match = PART_HEADING.match(line)
        if part_match:
            parts.append({"label": part_match.group(1), "title": part_match.group(2), "rows": []})
        elif parts and CHAPTER_ROW.match(line):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            parts[-1]["rows"].append(cells)
        elif line.startswith("## ") and parts and parts[-1]["rows"]:
            if line.startswith("## 付録"):
                break
    return parts


LIST_TAG = re.compile(r'<(ol|ul)\b([^>]*)class="([^"]*)"')


def keep_unmarked_lists_plain(text: str) -> str:
    """印の形を書いていない箇条（部の帯、手で組んだ参考文献）に list-none を足す。

    元の CSS では箇条に印が付かなかったが、Textbook Creator のテーマは本文の箇条に印を付けるので。
    """

    def add(match: re.Match[str]) -> str:
        tag, before, classes = match.groups()
        if re.search(r"(^|\s)list-", classes):
            return match.group(0)
        return f'<{tag}{before}class="list-none pl-0 {classes}"'

    return LIST_TAG.sub(add, text)


def rename_color_classes(text: str) -> str:
    """class 属性の中の色の名前だけを置き換える（本文の言葉は変えない）。"""

    def rename(token: str) -> str:
        match = COLOR_CLASS.match(token)
        if match is None:
            return token
        variants, prefix, name, soft = match.groups()
        return f"{variants}{prefix}{COLOR_NAMES[name]}{soft or ''}"

    return CLASS_ATTRIBUTE.sub(
        lambda match: 'class="' + " ".join(rename(token) for token in match.group(1).split()) + '"',
        text,
    )


def page_fragment(draft: str) -> str:
    """元のページ全体の HTML から、本文だけの断片を取り出す。

    章の頭の導入文（header の中の段落）は本文の最初に残し、ページの最後の更新日は本文の最後に残す。
    章番号・題（h1）・参考文献の節（一覧はプログラムが作る）・前後のページへのリンクは外す。
    """
    header = HEADER_BLOCK.search(draft)
    main = MAIN_BLOCK.search(draft)
    if header is None or main is None:
        raise ValueError("header か main がない")
    lead = [
        paragraph
        for paragraph in re.findall(r"<p\b[^>]*>.*?</p>", header.group(1), re.S)
        if "max-w-prose" in paragraph
    ]
    body, references_removed = REFERENCES_SECTION.subn("", main.group(1))
    if "<!--REFS-->" in body or references_removed > 1:
        raise ValueError("参考文献の節の形が想定と違う")
    body = PAGE_LINKS.sub("", body).strip()
    footer = FOOTER_BLOCK.search(draft)
    tail = (
        [f'<p class="mt-12 text-[14px] text-ink-muted">{footer.group(1).strip()}</p>']
        if footer
        else []
    )
    return keep_unmarked_lists_plain(rename_color_classes("\n".join([*lead, body, *tail]) + "\n"))


def cover_fragment(draft: str) -> str:
    """表紙の原稿から、表紙の本文を取り出す。目次の節は、目次の印（プログラムが作る）に替える。"""
    header = HEADER_BLOCK.search(draft)
    main = MAIN_BLOCK.search(draft)
    if header is None or main is None:
        raise ValueError("表紙に header か main がない")
    intro = TITLE_HEADING.sub("", header.group(1)).strip()
    body = main.group(1)
    toc_start = body.index('<h2 id="toc"')
    toc_heading_end = body.index("</h2>", toc_start) + len("</h2>")
    toc_end = body.index("<!-- 参考文献 -->")
    body = body[:toc_heading_end] + "\n" + TOC_MARKER + "\n" + body[toc_end:]
    footer = FOOTER_BLOCK.search(draft)
    tail = (
        f'<p class="mt-12 text-[14px] text-ink-muted">{footer.group(1).strip()}</p>'
        if footer
        else ""
    )
    return keep_unmarked_lists_plain(rename_color_classes(f"{intro}\n{body.strip()}\n{tail}\n"))


def figure_source(text: str) -> str:
    """図が読む CSS と素材の場所を、Textbook Creator の決まりに合わせる。"""
    text = text.replace("../site/assets/tailwind.css", "../site/assets/book.css")
    text = text.replace("../site/assets/aws-icons/", f"../assets/{ICONS_ASSET}/")
    return rename_color_classes(text)


def part_titles(source: Path) -> list[str]:
    """表紙の目次の部の名前（「第I部　全体像」。添え書きの small は外す）。"""
    draft = (source / "src" / INDEX_ID / "draft.html").read_text(encoding="utf-8")
    toc = draft[draft.index('<h2 id="toc"') : draft.index("<!-- 参考文献 -->")]
    titles = [
        # 「第I部　全体像」の全角の空白は残す（plain_text は空白を 1 つの半角にまとめるので使わない）
        html.unescape(TAGS.sub("", re.sub(r"<small.*?</small>", "", heading, flags=re.S))).strip()
        for heading in re.findall(r"<h3\b[^>]*>(.*?)</h3>", toc, re.S)
    ]
    return [title for title in titles if title != "付録"]


def appendix_plans(source: Path) -> list[AppendixPlan]:
    plans = []
    for appendix_id in APPENDIX_IDS:
        draft = (source / "src" / appendix_id / "draft.html").read_text(encoding="utf-8")
        title = TITLE_HEADING.search(draft)
        assert title is not None, appendix_id
        plans.append(AppendixPlan(id=appendix_id, title=plain_text(title.group(1))))
    return plans


def chapter_plan(row: list[str], state: dict[str, Any]) -> ChapterPlan:
    number = int(row[0])
    # 第 I〜VI 部：章 | タイトル | 主な内容 | 主な一次資料 | 表現 | 状態
    # 第 VII 部：  章 | ユースケース | 統合パターン | 主な一次資料 | 状態
    if len(row) >= 6:
        scope, sources = row[2], row[3]
    else:
        scope, sources = f"{row[1]}。統合パターン：{row[2]}", row[3]
    return ChapterPlan(
        id=f"ch{number:02d}",
        title=state.get("title") or row[1],
        scope=scope,
        key_sources=[key.strip() for key in sources.split(",") if key.strip()],
    )


def section_points(design_rows: list[list[str]], section_id: str, draft: str) -> list[str]:
    points = [row[2] for row in design_rows if len(row) >= 3 and row[0] == section_id]
    points += [
        f"{number}　{plain_text(title)}"
        for number, title in SUBSECTION_HEADING.findall(draft)
        if number.rsplit(".", 1)[0] == section_id
    ]
    return points


def chapter_detail(source: Path, chapter_id: str) -> ChapterDetail:
    chapter_dir = source / "src" / chapter_id
    draft = (chapter_dir / "draft.html").read_text(encoding="utf-8")
    design_path = chapter_dir / "design.md"
    design = design_path.read_text(encoding="utf-8") if design_path.exists() else ""
    section_rows = table_rows(design, "## 節構成")
    figure_purposes = {
        Path(row[1].strip("`")).stem.split("_")[0]: row[2]
        for heading in re.findall(r"^## 図.*$", design, re.M)
        for row in table_rows(design, heading)
        if len(row) >= 3 and row[1].strip("`").startswith("fig-")
    }
    sections = []
    for section_id, title in SECTION_HEADING.findall(draft):
        title = plain_text(title)
        if title == "参考文献":
            continue  # 参考文献の一覧は Textbook Creator がページを組むときに付ける
        sections.append(
            SectionPlan(
                id=section_id,
                title=title,
                points=section_points(section_rows, section_id, draft) or [title],
            )
        )
    # 図とリストは本文から拾う（章設計の表の形が章ごとに違うので）。図の狙いは章設計の表にあれば使う
    figures = []
    for block in FIGURE_BLOCK.findall(draft):
        image = FIGURE_IMAGE.search(block)
        caption = FIGURE_CAPTION.search(block)
        # 他の章の図（図 0-1 など）と、まとめでの再掲は、この章の図として数えない
        if image is None or image.group(1)[4:6] != chapter_id[2:]:
            continue
        if any(figure.id == image.group(1) for figure in figures):
            continue
        caption_text = plain_text(caption.group(1)) if caption else image.group(1)
        title = caption_text.split("。")[0]
        purpose = figure_purposes.get(image.group(1), caption_text)
        figures.append(Artifact(id=image.group(1), title=title, purpose=purpose))
    listings: dict[str, Artifact] = {}
    for chapter_number, listing_number, caption in LISTING_CAPTION.findall(draft):
        listing_id = f"code-{int(chapter_number):02d}-{listing_number}"
        if int(chapter_number) == int(chapter_id[2:]) and listing_id not in listings:
            title = f"リスト {chapter_number}-{listing_number}"
            listings[listing_id] = Artifact(id=listing_id, title=title, purpose=plain_text(caption))
    code = list(listings.values())
    return ChapterDetail(
        chapter_id=chapter_id,
        sections=sections,
        figures=figures,
        code=code,
        acceptance=[
            "機械の検査と 2 つの検査役（内容・文体、出典）に合格すること",
            "章設計（取り込み元の src/<章>/design.md。write/imported/<章>/ に写した）に沿っていること",
        ],
    )


def read_glossary(source: Path) -> list[Term]:
    terms = []
    for line in (
        (source / "src" / "appC" / "glossary.tsv").read_text(encoding="utf-8").splitlines()[1:]
    ):
        fields = line.split("\t")
        if len(fields) < 5 or not fields[0].strip():
            continue
        term, _reading, english, definition, section = (field.strip() for field in fields[:5])
        chapter_number = section.split(".")[0]
        if not chapter_number.isdigit():
            continue
        label = f"{term}（{english}）" if english else term
        terms.append(
            Term(term=label, definition=definition, first_chapter=f"ch{int(chapter_number):02d}")
        )
    return terms


def build_design(
    source: Path, loop_state: dict[str, dict[str, Any]]
) -> tuple[Outline, list[PartDetail]]:
    parts = []
    details = []
    short_titles = part_titles(source)
    for index, part in enumerate(read_table_of_contents(source), start=1):
        chapters = [
            chapter_plan(row, loop_state.get(f"ch{int(row[0]):02d}", {})) for row in part["rows"]
        ]
        first, last = chapters[0].id[2:].lstrip("0"), chapters[-1].id[2:].lstrip("0")
        parts.append(
            PartPlan(
                id=f"p{index}",
                title=short_titles[index - 1],
                goal=f"{part['title']}（第 {first}〜{last} 章）の内容を説明し、設計に使える",
                chapters=chapters,
            )
        )
        details.append(
            PartDetail(
                part_id=f"p{index}",
                chapters=[chapter_detail(source, chapter.id) for chapter in chapters],
            )
        )
    outline = Outline(
        title=BOOK_TITLE,
        summary=(
            "第 I 部で構成要素とエンジニアリングの層の全体像と最小のループを示し、第 II〜V 部で"
            "プロンプトとコンテキスト、ハーネス、ループ、グラフの各層を Anthropic API を直接呼ぶコードと概念図で"
            "説明する。第 VI 部で AWS（Amazon Bedrock と Amazon Bedrock AgentCore）に移して既存システムに"
            "組み込む方法を扱い、第 VII 部で 6 件のユースケースに当てはめる。"
        ),
        parts=parts,
        glossary=read_glossary(source),
        appendices=appendix_plans(source),
        conventions=[
            "本文は「です・ます」調。見出しや図中ラベルは体言止め（guide/01 の 3 章）",
            "見出しは内容を表す具体的な名詞句にし、比喩・口語にしない。すべてに項番を付ける",
            "各社の比較を無理に入れない。各社の資料は「〇〇社は〜と説明している」の形で引く",
            "評価とセキュリティの観点を各章のコラムにする",
            "詳しい決まりは design/guide/（取り込み元の guide/ の写し）の 01_編集方針.md と 02_図解スタイルガイド.md",
        ],
        assumptions=[
            f"取り込み（{now_iso()[:10]}）：要件書・設計書は、取り込み元の guide/ と"
            "各章の design.md・本文の見出しからプログラムで作った。計画フェーズは動かしていない",
            "取り込み：部の到達目標は元の目次に記載がないので、部の題と章の範囲から作った",
            "取り込み：図の AWS 公式アイコン（2026-01-30 版）は、取り込み元の site/assets/aws-icons/ を"
            "assets/aws-icons/ に写した。人が置く素材としては登録していない",
            "取り込み：付録 B・C・D の一覧は Textbook Creator の一覧に替えた（元の、発行元ごとの分け方と"
            "五十音の並べ方は持ち込んでいない）",
        ],
    )
    return outline, details


def git_revision(source: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(source), "describe", "--always", "--dirty"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() or "unknown"


def copy_tree(source: Path, target: Path) -> None:
    shutil.copytree(source, target, ignore=SKIPPED_NAMES, dirs_exist_ok=False)


def copy_sources(source: Path, paths: BookPaths, chapter_ids: list[str]) -> None:
    copy_tree(source / "code", paths.code_dir)
    copy_tree(source / "site" / "assets" / "aws-icons", paths.assets_dir / ICONS_ASSET)
    (paths.assets_dir / ICONS_ASSET / "README.md").write_text(
        "# AWS 公式アーキテクチャアイコン（2026-01-30 版）\n\n"
        "第 VI・VII 部の構成図で使う。図からは ../assets/aws-icons/… で読む。"
        "取り込み元の site/assets/aws-icons/ から写した。\n",
        encoding="utf-8",
    )
    paths.figures_dir.mkdir(parents=True)
    for figure in sorted((source / "diagrams").glob("fig-*.html")):
        target = paths.figures_dir / figure.name
        target.write_text(figure_source(figure.read_text(encoding="utf-8")), encoding="utf-8")
    imported_dir = paths.write_dir / "imported"
    for chapter_dir in sorted((source / "src").iterdir()):
        if not chapter_dir.is_dir():
            continue
        is_chapter = chapter_dir.name in chapter_ids
        for file in sorted(chapter_dir.iterdir()):
            # 元の原稿はすべて write/imported/ に残し、原稿の置き場所には変えたものを置く
            original = imported_dir / chapter_dir.name / file.name
            original.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file, original)
            target = paths.manuscript_dir / chapter_dir.name / file.name
            if file.name == "draft.html":
                text = file.read_text(encoding="utf-8")
                converted = (
                    cover_fragment(text) if chapter_dir.name == INDEX_ID else page_fragment(text)
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(converted, encoding="utf-8")
            elif file.name in ("references.tsv", "glossary.tsv") or not is_chapter:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(file, target)
    copy_tree(source / "guide", paths.design_dir / "guide")
    shutil.copy2(source / "todo.md", paths.design_dir / "guide" / "todo.md")
    shutil.copy2(source / "loop" / "progress.md", imported_dir / "loop_progress.md")
    shutil.copy2(source / "loop" / "chapters.json", imported_dir / "loop_chapters.json")
    copy_tree(source / "review_book", imported_dir / "review_book")


def build_book(paths: BookPaths, outline: dict[str, Any]) -> list[str]:
    """ページ・CSS・図の PNG を書き出す（Textbook Creator の書き出しと同じ部品を使う）。"""
    build_all_pages(paths, outline)
    renderer = BrowserRenderer()
    problems = renderer.build_stylesheet(paths)
    problems += renderer.render_figures(paths, sorted(paths.figures_dir.glob("fig-*.html")))
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--source", type=Path, required=True, help="AI_Agent_System_Textbook のフォルダ"
    )
    parser.add_argument("--books-dir", type=Path, default=DEFAULT_BOOKS_DIR)
    parser.add_argument(
        "--build", action="store_true", help="取り込んだあと、ページ・CSS・図の PNG を書き出す"
    )
    args = parser.parse_args()
    source = args.source.expanduser().resolve()
    root = args.books_dir / BOOK_FOLDER
    if root.exists():
        raise SystemExit(f"もうあります：{root}（取り込み直すときは、先にフォルダを脇に移す）")

    missing = [name for name in SCHEMA["required"] if not REQUIREMENTS.get(name)]
    problems = validate(REQUIREMENTS) + [f"要件書の必須の項目がない：{name}" for name in missing]
    loop_chapters = json.loads((source / "loop" / "chapters.json").read_text(encoding="utf-8"))
    loop_state = {chapter["id"]: chapter for chapter in loop_chapters["chapters"]}
    outline, details = build_design(source, loop_state)
    problems += check_outline(outline)
    for detail in details:
        problems += check_part(outline, detail)
    chapter_ids = [chapter.id for part in outline.parts for chapter in part.chapters]
    unknown_states = [chapter_id for chapter_id in chapter_ids if chapter_id not in loop_state]
    problems += [f"元のループの状態に章がない：{chapter_id}" for chapter_id in unknown_states]
    if problems:
        raise SystemExit("取り込めない：\n" + "\n".join(f"- {problem}" for problem in problems))

    root.mkdir(parents=True)
    paths = BookPaths(root)
    copy_sources(source, paths, chapter_ids)

    intake = IntakeStore(paths.requirements_dir)
    intake.save_draft(REQUIREMENTS)
    intake.commit(REQUIREMENTS)
    plan = PlanStore(paths)
    plan.save_outline(outline)
    for detail in details:
        plan.save_part(detail)
    plan.freeze(requirements_version=1, issues=[])
    design = plan.latest_design()
    assert design is not None

    progress = build_progress(design, f"v{design['version']:03d}", None)
    for chapter in progress.chapters:
        state = loop_state[chapter.id]
        chapter.attempts = max(1, int(state.get("attempts") or 0))
        if state["status"] == "done":
            chapter.status = "passed"
            chapter.note = IMPORTED_NOTE
        else:
            # 元のループは要確認の章の試行の数を残していないので、上限まで試したものとして写す
            chapter.attempts = max(chapter.attempts, int(loop_chapters["max_attempts_per_chapter"]))
            chapter.status = "needs_human"
            chapter.note = "取り込み元の教科書のループで要確認：" + (state.get("note") or "")
    WriteStore(paths).save_progress(progress)
    Ledger(paths).save(initial_entries(design["outline"]))

    build_problems = build_book(paths, design["outline"]) if args.build else []
    # book.json を最後に書く（それまでは本の一覧に出ない）
    write_json_atomic(
        paths.meta_path,
        {
            "name": BOOK_TITLE,
            "simulate": False,
            "created_at": now_iso(),
            "imported_from": {
                "path": SOURCE_LABEL,
                "revision": git_revision(source),
                "imported_at": now_iso(),
            },
        },
    )
    counts = progress.counts()
    print(
        f"取り込んだ：{root}\n"
        f"  章 {len(progress.chapters)}（合格 {counts['passed']}、要確認 {counts['needs_human']}）、"
        f"付録 {len(outline.appendices)}、用語 {len(outline.glossary)}"
    )
    for problem in build_problems:
        print(f"  書き出しの問題：{problem}")


if __name__ == "__main__":
    main()
