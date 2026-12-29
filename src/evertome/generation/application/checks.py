"""章の機械の検査（関門の一部）。check_chapter.py（教科書のループ）を移したもの。

エージェントが「終わった」と言っても、この検査に通らなければ合格にしない。
内容の正しさや文体はここでは測れないので、2 つの検査役の判定と合わせて関門で決める。
必須の見出しは決め打ちにせず、設計書の節の番号から確かめる。

ここには、検査を動かす入口も置く。
- machine_check：1 章の書き出しと機械の検査（関門と、執筆が動かす textbook chapter の両方が使う）
- page_problems：修正・仕上げで直したページの機械の検査
- 書き出し（本物か作り物か）は、entrypoints/bootstrap.py が BookServices.renderer として差し込む
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from evertome.generation.application.assets import placed_files, required_assets
from evertome.generation.application.services import BookServices
from evertome.generation.application.site import listing_versions, listings, quality
from evertome.generation.application.site.appendix import ALL_REFERENCES_MARKER
from evertome.generation.application.site.pages import CITATION, build_all_pages, read_references
from evertome.generation.application.site.rebuild import rebuild_site
from evertome.generation.domain.design import TOC_MARKER, VideoBuilder, appendix_plan, cover_plan
from evertome.generation.domain.layout import COVER_ID, BookPaths, is_appendix
from evertome.generation.domain.ledger import LedgerEntry, avoid_hits
from evertome.generation.domain.ports import BookFiles, Renderer

# 使ってよい文字の大きさ（ページは 5 段階、図は 3 段階）
PAGE_FONT_SIZES = {14, 17, 19, 22, 32}


FIGURE_FONT_SIZES = {14, 16, 18}


# 生成されたページに見える飾りと、ページの作りで使わないもの
FORBIDDEN_CLASSES = {
    "tracking-wider": "字間を広げた飾りのラベル",
    "dark:": "ダークモード用のクラス",
}


FORBIDDEN_MARKUP = {
    " ・ ": "中黒でメタ情報をつなぐ書き方",
    "→</a>": "リンクの後ろの矢印",
    "<style": "独自の CSS（テーマの部品を使う）",
    "<script": "スクリプト",
}


EXTERNAL_ASSET = re.compile(r'<(?:link|script|img)\b[^>]*(?:src|href)="(https?:)?//', re.I)


FIGURE_NAME = re.compile(r"fig-(\d{2})-(\d{2})_[a-z0-9-]+\.html")


# 値の伏せ字（#91）。動かしていないコードの出力例・表の数字・学習曲線を、執筆の役が x で
# 埋めて場所だけ取ったもの（x.xxx、xx.x、x,xxx、0.xxx、x.xxe-xx、xx）と、図の「未測定」のメモ。
# バージョンの書き方（2.x.x、0.x）や、例の URL（xxxx.example.com）は伏せ字にしない
PLACEHOLDER = re.compile(
    r"(?<![A-Za-z0-9_.])(?:x+(?:[.,]x+)+(?:e[-+]?x+)?|0\.x{2,}|x{2,})"
    r"(?![A-Za-z0-9_])(?!\.[A-Za-z])|未測定"
)


@dataclass(frozen=True)
class ChapterPlan:
    part: dict[str, Any]
    chapter: dict[str, Any]  # 構成の章（範囲、つながり、根拠の資料）
    detail: dict[str, Any]  # 細分化（節、図、コード、合格の条件）


def chapter_plan(design: dict[str, Any], chapter_id: str) -> ChapterPlan:
    if chapter_id == COVER_ID:
        return ChapterPlan(*cover_plan(design["outline"]))  # 表紙の本文（#80）
    for item in design["outline"].get("appendices", []):
        if item["id"] == chapter_id:
            return ChapterPlan(*appendix_plan(item))
    details = {
        detail["chapter_id"]: detail
        for part_detail in design.get("parts", [])
        for detail in part_detail.get("chapters", [])
    }
    for part in design["outline"]["parts"]:
        for chapter in part["chapters"]:
            if chapter["id"] == chapter_id:
                return ChapterPlan(part, chapter, details.get(chapter_id, {}))
    raise KeyError(f"設計書に {chapter_id} がありません")


def visible_text(fragment: str) -> str:
    return re.sub(r"<[^>]+>", " ", fragment)


def heading_numbers(page_html: str) -> list[str]:
    main = page_html.split("<main", 1)[-1]
    numbers = []
    for match in re.finditer(r"<h([23])[^>]*>(.*?)</h\1>", main, re.S):
        text = re.sub(r"<[^>]+>", "", match.group(2)).strip()
        number = re.match(r"((?:\d+|[A-Z])(?:\.\d+)+)[\s　]", text)
        if number:
            numbers.append(number.group(1))
    return numbers


REFERENCE_HEADINGS = ("参考文献", "参考資料", "出典一覧")


def check_headings(fragment: str, problems: list[str]) -> None:
    """見出しにはすべて番号を付ける（教科書の検査と同じ）。参考文献の一覧は本文に書かない。"""
    for match in re.finditer(r"<h([23])[^>]*>(.*?)</h\1>", fragment, re.S):
        text = re.sub(r"<[^>]+>", "", match.group(2)).strip()
        listed = ALL_REFERENCES_MARKER in fragment  # 付録に全章の一覧を差し込むときだけ書ける
        if any(word in text for word in REFERENCE_HEADINGS) and not listed:
            problems.append(
                f"本文に「{text}」の節がある（参考文献の一覧はプログラムが作る。本文には書かない）"
            )
        elif not re.match(r"(?:\d+|[A-Z])(?:\.\d+)+[\s\u3000]", text):
            problems.append(f"見出し「{text}」に番号がない（h2 は「1.2　題」、h3 は「1.2.1　題」）")


def check_references(paths: BookPaths, chapter_id: str, fragment: str, problems: list[str]) -> None:
    references_path = paths.references_path(chapter_id)
    if not references_path.exists():
        return
    references, reference_problems = read_references(references_path.read_text(encoding="utf-8"))
    problems += reference_problems
    listed = {reference.key: reference for reference in references}
    cited = set(CITATION.findall(fragment))
    if not cited and not is_appendix(chapter_id):
        problems.append("本文に出典（{{キー}}）が 1 つもない")
    for key in sorted(cited - listed.keys()):
        problems.append(f"本文の出典 {key} が references.tsv にない")
    # 同じキーは本全体で同じ資料を指す（ほかの章の references.tsv と照らす）
    for other in sorted(paths.manuscript_dir.glob("*/references.tsv")):
        if other.parent.name == chapter_id:
            continue
        others, _ = read_references(other.read_text(encoding="utf-8"))
        for reference in others:
            mine = listed.get(reference.key)
            if mine and set(mine.urls) != set(reference.urls):
                problems.append(
                    f"出典のキー {reference.key} が {other.parent.name} では別の URL を指している"
                    "（同じ資料なら URL をそろえ、別の資料ならキーを変える）"
                )


def check_page(
    paths: BookPaths, page_html: str, plan: ChapterPlan, chapter_id: str, problems: list[str]
) -> None:
    if CITATION.search(page_html):
        problems.append("ページに置き換わっていない {{キー}} が残っている")
    for number in sorted(set(re.findall(r'href="#ref-(\d+)"', page_html)), key=int):
        if f'id="ref-{number}"' not in page_html:
            problems.append(f"出典 [{number}] の参考文献がない")
    page_dir = paths.built_page_path(chapter_id).parent
    for tag in re.findall(r"<img\b[^>]*>", page_html):
        source = re.search(r'src="([^"]+)"', tag)
        alt = re.search(r'alt="([^"]*)"', tag)
        name = source.group(1) if source else "（src なし）"
        if source is None or not (page_dir / source.group(1)).resolve().exists():
            problems.append(f"画像がない：{name}")
        if alt is None or not alt.group(1).strip():
            problems.append(f"画像の alt が空：{name}")
    images = len(re.findall(r"<img\b", page_html))
    captions = len(re.findall(r"<figcaption\b", page_html))
    if images != captions:
        problems.append(f"図の数（{images}）とキャプションの数（{captions}）が合わない")
    numbers = heading_numbers(page_html)
    if not numbers:
        problems.append("番号の付いた見出し（h2）が 1 つもない")
    for section in plan.detail.get("sections", []):
        if section["id"] not in numbers:
            problems.append(
                f"設計書の節 {section['id']}「{section['title']}」の見出しがない"
                f"（見出しは「{section['id']}　題」の形）"
            )


def check_markup(text: str, where: str, allowed_sizes: set[int], problems: list[str]) -> None:
    for size in sorted({int(value) for value in re.findall(r"text-\[(\d+)px\]", text)}):
        if size not in allowed_sizes:
            problems.append(f"{where}で使わない文字の大きさ {size}px がある")
    classes = " ".join(re.findall(r'class="([^"]*)"', text))
    for pattern, explanation in FORBIDDEN_CLASSES.items():
        if pattern in classes:
            problems.append(f"{where}に使わないと決めたクラス「{pattern}」がある（{explanation}）")
    for pattern, explanation in FORBIDDEN_MARKUP.items():
        if pattern in text:
            problems.append(
                f"{where}に使わないと決めたもの「{pattern.strip()}」がある（{explanation}）"
            )
    if EXTERNAL_ASSET.search(text):
        problems.append(
            f"{where}が外の CSS・スクリプト・画像を読んでいる"
            "（オフラインで読めるよう、本の中に置く）"
        )


PLACEHOLDER_PROBLEM = "値の伏せ字が"


def check_placeholders(text: str, where: str, problems: list[str]) -> None:
    """値の伏せ字が残っていたら不合格にする（伏せ字のまま合格して公開されないように。#91）。"""
    hits = PLACEHOLDER.findall(text)
    if hits:
        examples = "、".join(f"「{hit}」" for hit in dict.fromkeys(hits))
        problems.append(
            f"{where}に{PLACEHOLDER_PROBLEM} {len(hits)} か所ある（{examples[:80]}）。"
            "コードを動かした出力の値で埋める（値を作らない。出力例・表・図を消して片づけない）"
        )


def check_ledger(text: str, where: str, entries: list[LedgerEntry], problems: list[str]) -> None:
    for phrase, entry in avoid_hits(text, entries):
        problems.append(
            f"{where}に台帳で使わない言い方「{phrase}」がある（{entry.subject}は「{entry.value}」と書く）"
        )


def check_figures(
    paths: BookPaths,
    files: BookFiles,
    chapter_id: str,
    plan: ChapterPlan,
    renderer: Renderer,
    problems: list[str],
) -> None:
    sources = files.figure_sources(chapter_id)
    for source in sources:
        if not FIGURE_NAME.fullmatch(source.name):
            problems.append(
                f"図のファイル名 {source.name} が"
                "「fig-章2桁-図2桁_英小文字の名前.html」になっていない"
            )
    # CSS が変わると、ほかの章の図も古くなる。どの章の図も描き直し、問題はこの章の分だけ出す
    every_figure = (
        sorted(paths.figures_dir.glob("fig-*.html")) if paths.figures_dir.exists() else []
    )
    names = {source.name for source in sources}
    problems += [
        problem
        for problem in renderer.render_figures(paths, files.stale_figures(every_figure))
        if any(name in problem for name in names) or "図の書き出しが" in problem
    ]
    for source in files.stale_figures(sources):
        problems.append(f"図 {source.name} の PNG ができていない")
    if missing := missing_figures(plan.detail, len(sources)):
        problems.append(missing)


def missing_figures(detail: dict[str, Any], drawn: int) -> str:
    """設計書の図に足りないか。手順図と動く図は組み立てで作られるので、描いた図に足して数える。"""
    planned = len(detail.get("figures", []))
    made = drawn + sum(
        bool(point.get(kind))
        for section in detail.get("sections", [])
        for point in section["points"]
        if isinstance(point, dict)
        for kind in ("svg", "stage", "animation", "video")
    )
    return f"図が設計書の {planned} 枚に対して {made} 枚しかない" if made < planned else ""


def check_figure_images(paths: BookPaths, source: Path, problems: list[str]) -> None:
    """図が読む画像（素材）が、本の中にあるか。"""
    text = source.read_text(encoding="utf-8")
    for reference in re.findall(r'<img\b[^>]*\bsrc="([^"]+)"', text):
        if re.match(r"(https?:)?//|data:", reference):
            continue  # 外のものは EXTERNAL_ASSET が止める。data: は埋め込み
        target = (source.parent / reference).resolve()
        if not target.is_relative_to(paths.root.resolve()):
            problems.append(f"図 {source.name} が本の外のファイルを読んでいる：{reference}")
        elif not target.is_file():
            problems.append(f"図 {source.name} が読む画像がない：{reference}")


def check_required_assets(
    paths: BookPaths,
    files: BookFiles,
    design: dict[str, Any],
    chapter_id: str,
    problems: list[str],
) -> None:
    """設計書がこの章で使うと決めた素材を、どれかの図が実際に使っているか（似たもので代えない）。"""
    sources = files.figure_sources(chapter_id)
    texts = [source.read_text(encoding="utf-8") for source in sources]
    for asset in required_assets(design):
        if chapter_id not in asset.chapters:
            continue
        if placed_files(paths, asset) == 0:
            problems.append(
                f"設計書が求める素材「{asset.title}」が assets/{asset.id}/ に置かれていない"
            )
        elif not any(f"../assets/{asset.id}/" in text for text in texts):
            problems.append(
                f"設計書がこの章で使うと決めた素材「{asset.title}」を、どの図も使っていない"
                f"（図から ../assets/{asset.id}/… を読む。似た記号で代えない）"
            )


def check_code(paths: BookPaths, chapter_id: str, problems: list[str]) -> None:
    code_dir = paths.code_dir / chapter_id
    files = [path for path in code_dir.rglob("*") if path.is_file()] if code_dir.exists() else []
    if files and not (code_dir / "RUN_LOG.md").exists():
        problems.append(f"code/{chapter_id}/ に確かめ方の記録（RUN_LOG.md）がない")


def build_site(
    paths: BookPaths,
    design: dict[str, Any],
    chapter_id: str,
    video_builder: VideoBuilder | None = None,
) -> tuple[str, list[str]]:
    """全章のページを組み直し、この章のページと形の誤りを返す。"""
    return build_all_pages(paths, design["outline"], design.get("parts"), video_builder)[chapter_id]


def manuscript_problems(paths: BookPaths, chapter_id: str, entries: list[LedgerEntry]) -> list[str]:
    """原稿と参考文献だけで確かめられる誤り（ページ・CSS・図を書き出さずに済むもの）。

    関門の機械の検査の前半。修正フェーズは、これを使って誤りを修正項目の候補にする。
    """
    problems: list[str] = []
    for path in (paths.draft_path(chapter_id), paths.references_path(chapter_id)):
        if not path.exists():
            problems.append(f"{path.relative_to(paths.root).as_posix()} がない")
    if not paths.draft_path(chapter_id).exists():
        return problems
    fragment = paths.draft_path(chapter_id).read_text(encoding="utf-8")
    check_references(paths, chapter_id, fragment, problems)
    check_headings(fragment, problems)
    check_markup(fragment, "本文", PAGE_FONT_SIZES, problems)
    check_ledger(visible_text(fragment), "本文", entries, problems)
    check_placeholders(visible_text(fragment), "本文", problems)
    if re.search(r"<h1\b", fragment):
        problems.append("本文に h1 がある（章の題はページを組むときに付ける。見出しは h2 から）")
    return problems


def check_chapter(
    paths: BookPaths,
    files: BookFiles,
    design: dict[str, Any],
    chapter_id: str,
    entries: list[LedgerEntry],
    renderer: Renderer,
    video_builder: VideoBuilder | None = None,
    *,
    save_measurements: bool = False,
    requirements: dict[str, Any] | None = None,
) -> list[str]:
    """機械で確かめられる条件をすべて見て、不合格の理由を返す（空なら合格）。

    ページ・CSS・図の PNG も、ここで作り直す（古いままの書き出しで検査しない）。
    """
    plan = chapter_plan(design, chapter_id)
    problems = manuscript_problems(paths, chapter_id, entries)
    if save_measurements and plan.detail.get("quality_version"):
        # 正式検査だけが古い実測を失効させる。章コマンドは成功・失敗とも記録を変えない。
        (paths.write_dir / "measurements" / f"{chapter_id}.json").unlink(missing_ok=True)
    if not paths.draft_path(chapter_id).exists():
        return problems

    # ページ → CSS（ページと図のクラスから作る）→ 図の PNG の順に書き出してから、ページを確かめる
    page_html, build_problems = build_site(paths, design, chapter_id, video_builder)
    problems += build_problems
    if not build_problems:
        wrong = listings.verify(paths, chapter_id, plan.detail, renderer)
        # 読者の画面で動かない例も、動かした記録は残す（検査役に「動かしていない」と見せない）
        others = listing_versions.verify(
            paths,
            chapter_id,
            plan.detail,
            requirements or {},
            renderer,
            save=save_measurements,
        )
        problems += wrong or others  # 先に直すほうだけを出す（同じ指摘を並べない）
    problems += renderer.build_stylesheet(paths)
    if not build_problems:
        problems += quality.measure_stages(
            paths, chapter_id, plan.detail, renderer, save=save_measurements
        )
    if plan.detail.get("quality_version"):
        problems += quality.gaps(design, chapter_id)
        if not build_problems:
            problems += quality.measure(
                paths, chapter_id, plan.detail, renderer, save=save_measurements
            )
    for source in files.figure_sources(chapter_id):
        text = source.read_text(encoding="utf-8")
        check_markup(text, f"図 {source.name} ", FIGURE_FONT_SIZES, problems)
        check_ledger(visible_text(text), f"図 {source.name} ", entries, problems)
        check_placeholders(visible_text(text), f"図 {source.name} ", problems)
        check_figure_images(paths, source, problems)
    check_required_assets(paths, files, design, chapter_id, problems)
    check_figures(paths, files, chapter_id, plan, renderer, problems)
    check_page(paths, page_html, plan, chapter_id, problems)
    check_code(paths, chapter_id, problems)
    if chapter_id == COVER_ID and TOC_MARKER not in paths.draft_path(chapter_id).read_text(
        encoding="utf-8"
    ):
        problems.append(f"表紙の本文に目次の印 {TOC_MARKER} がない（0.3 の見出しのあとに書く）")
    return list(dict.fromkeys(problems))


def machine_check(
    services: BookServices, chapter_id: str, *, save_measurements: bool = False
) -> list[str]:
    """1 章の書き出しと機械の検査（関門と、執筆が動かす textbook chapter の両方が使う）。"""
    paths = services.paths
    design = services.plan.latest_design()
    if design is None:
        return ["確定した設計書がない"]
    return check_chapter(
        paths,
        services.files,
        design,
        chapter_id,
        services.ledger.entries(),
        services.renderer,
        services.video_builder,
        save_measurements=save_measurements,
        requirements=services.intake.latest(),
    )


def chapter_pages(design: dict[str, Any], pages: list[str]) -> list[str]:
    chapters = {
        chapter["id"] for part in design["outline"]["parts"] for chapter in part["chapters"]
    }
    return [page for page in pages if page in chapters]


def page_problems(services: BookServices, pages: list[str]) -> list[str]:
    """直すページの機械の検査。章は実行フェーズと同じ検査、付録と表紙はページの組み立てだけを見る。"""
    paths = services.paths
    design = services.plan.latest_design()
    if design is None:
        return ["確定した設計書がない"]
    chapters = chapter_pages(design, pages)
    problems: list[str] = []
    for chapter_id in chapters:
        problems += [
            f"{chapter_id}：{problem}"
            for problem in machine_check(services, chapter_id, save_measurements=True)
        ]
    others = [page for page in pages if page not in chapters]
    if others:
        problems += rebuild_site(services)  # 表紙・付録も、ページと CSS を一緒に作り直す（#82）
    for page_id in others:
        references_path = paths.references_path(page_id)
        if references_path.exists():
            _, reference_problems = read_references(references_path.read_text(encoding="utf-8"))
            problems += [f"{page_id}：{problem}" for problem in reference_problems]
        built = paths.build_dir / "index.html" if page_id == "index" else paths.page_path(page_id)
        if built.exists() and CITATION.search(built.read_text(encoding="utf-8")):
            problems.append(f"{page_id}：ページに置き換わっていない {{{{キー}}}} が残っている")
    return problems
