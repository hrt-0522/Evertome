"""実行フェーズの部品：台帳、ページの組み立て、機械の検査、書き出し。"""

import shutil
from pathlib import Path

import pytest
from tools import needs_tools

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.fake.rendering import SimulatedRenderer
from evertome.generation.adapters.rendering.browser import BrowserRenderer
from evertome.generation.adapters.storage.book_files import BookFileStore
from evertome.generation.application.checks import check_chapter, heading_numbers
from evertome.generation.application.reports import Review
from evertome.generation.application.site.pages import cited_keys, number_citations, read_references
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ledger import (
    LedgerCandidate,
    LedgerEntry,
    LedgerError,
    initial_entries,
)

OUTLINE = {
    "title": "試しの本",
    "summary": "流れ",
    "parts": [
        {
            "id": "p1",
            "title": "基礎",
            "goal": "分かる",
            "chapters": [
                {"id": "ch01", "title": "はじめに", "scope": "全体"},
                {"id": "ch02", "title": "つぎに", "scope": "部品"},
            ],
        }
    ],
    "glossary": [{"term": "パイプライン", "definition": "流れ", "first_chapter": "ch01"}],
    "conventions": ["です・ます で書く"],
}
DESIGN = {
    "version": 1,
    "requirements_version": 1,
    "outline": OUTLINE,
    "parts": [
        {
            "part_id": "p1",
            "chapters": [
                {
                    "chapter_id": "ch01",
                    "sections": [
                        {"id": "1.0", "title": "全体像", "points": []},
                        {"id": "1.1", "title": "背景", "points": []},
                    ],
                    "figures": [{"id": "fig-01-1", "title": "全体", "purpose": "示す"}],
                    "code": [],
                    "acceptance": [],
                }
            ],
        }
    ],
}
REFERENCES = "キー\t題\t発行元と日付\tURL\t確認日\t補足\nAWS-DEVOPS\tDevOps とは\tAWS 2026\thttps://aws.example/devops\t2026-11-09\t\n"
FIGURE = (
    '<!doctype html><html lang="ja"><head><meta charset="utf-8">'
    '<link rel="stylesheet" href="../site/assets/book.css"></head>'
    '<body class="m-0 h-[720px] w-[1280px] overflow-hidden bg-white font-sans text-ink">'
    '<div class="node-main absolute left-[100px] top-[100px] h-[80px] w-[300px] text-[16px]">'
    "全体</div></body></html>"
)
FIGURE_BLOCK = (
    '<figure class="my-8 border-2 border-ink p-4">'
    '<img src="../images/fig-01-01_overview.png" width="1280" height="720" alt="全体">'
    '<figcaption class="text-[14px]">図 1-1：全体</figcaption></figure>'
)
DRAFT = f"""<h2 id="s1-0" class="text-[22px]">1.0　全体像</h2>
<p>DevOps は考え方です{{{{AWS-DEVOPS}}}}。</p>
{FIGURE_BLOCK}
<h2 id="s1-1" class="text-[22px]">1.1　背景</h2>
<p>パイプラインで流します{{{{AWS-DEVOPS}}}}。</p>
"""


def write_chapter(root: Path, draft: str = DRAFT, figure: str = FIGURE) -> BookPaths:
    paths = BookPaths(root)
    paths.chapter_dir("ch01").mkdir(parents=True)
    paths.draft_path("ch01").write_text(draft, encoding="utf-8")
    paths.references_path("ch01").write_text(REFERENCES, encoding="utf-8")
    paths.figures_dir.mkdir()
    (paths.figures_dir / "fig-01-01_overview.html").write_text(figure, encoding="utf-8")
    return paths


def entries() -> list[LedgerEntry]:
    return initial_entries(OUTLINE)


# ---- 台帳 ----


def candidate(value: str, avoid: list[str] | None = None, subject="pipeline") -> LedgerCandidate:
    return LedgerCandidate(kind="用語", subject=subject, value=value, avoid=avoid or [], basis="")


def test_ledger_starts_from_the_glossary_and_conventions(tmp_path):
    first = entries()
    assert [(e.kind, e.value, e.decided_in) for e in first] == [
        ("用語", "パイプライン", "計画"),
        ("表記", "です・ます で書く", "計画"),
    ]


def test_ledger_merge_keeps_conflicts_out(tmp_path):
    paths = BookPaths(tmp_path)
    ledger = open_book(paths.root).ledger
    ledger.save(entries())
    added, conflicts = ledger.merge("ch01", [candidate("CI/CD", ["CICD"])])
    assert [entry.decided_in for entry in added] == ["ch01"] and not conflicts
    # 同じものは入れ直さない。同じ決めごとに別の値・使わない言い方との衝突は入れない
    added, conflicts = ledger.merge(
        "ch02",
        [
            candidate("CI/CD", ["CICD"]),
            candidate("CI-CD"),
            candidate("CICD", subject="別の決めごと"),
            candidate("流れ", ["パイプライン"], subject="流れの呼び方"),
        ],
    )
    assert added == []
    assert [c.reason for c in conflicts] == [
        "同じ決めごとに、違う値が決まっている",
        "この値は、台帳で使ってはいけない言い方になっている",
        "台帳の正しい値を、使ってはいけない言い方にしている",
    ]
    assert "## ch02" in paths.conflicts_path.read_text(encoding="utf-8")
    assert len(ledger.entries()) == 3


def test_ledger_candidates_wait_for_a_person(tmp_path):
    paths = BookPaths(tmp_path)
    ledger = open_book(paths.root).ledger
    ledger.save(entries())
    assert [entry.id for entry in ledger.all_entries()] == ["L001", "L002"]
    added, conflicts = ledger.merge(
        "仕上げ",
        [
            candidate("ツール", ["道具"], subject="tool"),
            candidate("1 つ目", ["一つ目"], subject="序数"),
            candidate(
                "一つ目", ["1 つ目"], subject="序数の書き方"
            ),  # 候補どうしの食い違いは両方入る
            # 決定と矛盾するものも候補に入れ、理由をメモする（振り分けか人が決める）
            candidate("CICD", subject="パイプライン"),
        ],
        status="candidate",
    )
    assert [entry.id for entry in added] == ["L003", "L004", "L005", "L006"]
    assert len(conflicts) == 1 and "矛盾する" in added[-1].note
    # 候補は機械の検査と役に渡す決定には入らない
    assert [entry.id for entry in ledger.entries()] == ["L001", "L002"]
    assert ledger.counts() == {"decided": 2, "candidate": 4, "rejected": 0}

    # 広すぎる「使ってはいけない言い方」を削ってから承認する
    ledger.edit("L003", avoid=[])
    assert ledger.approve("L003").avoid == []
    ledger.approve("L004")
    # 決定と矛盾する候補は承認できない
    with pytest.raises(LedgerError, match="L004"):
        ledger.approve("L005")
    ledger.reject("L005")
    with pytest.raises(LedgerError):
        ledger.approve("L005")
    with pytest.raises(KeyError):
        ledger.approve("L999")
    ledger.reject("L006")  # 決定と矛盾して入った候補
    assert ledger.counts() == {"decided": 4, "candidate": 0, "rejected": 2}

    # 却下したものも、同じ候補はまた足さない
    added, _ = ledger.merge(
        "修正 R001", [candidate("一つ目", ["1 つ目"], subject="序数の書き方")], "candidate"
    )
    assert added == []


def test_review_passes_only_without_errors_and_with_previous_errors_fixed():
    base = {"scope": "章全体", "errors": []}
    assert Review.model_validate(base).passed
    unfixed = {"previous_error": "誤り", "fixed": False, "note": "残っている"}
    assert not Review.model_validate({**base, "previous_error_checks": [unfixed]}).passed
    error = {"location": "1.1", "problem": "p", "reason": "r", "fix": "f"}
    assert not Review.model_validate({**base, "errors": [error]}).passed


# ---- ページの組み立て ----


def test_citations_are_numbered_in_order_of_first_use():
    fragment = "A{{B-1}} B{{A-2}} C{{B-1}} D{{NONE}}"
    order = [key for key in cited_keys(fragment) if key != "NONE"]
    assert order == ["B-1", "A-2"]
    text = number_citations(fragment, order)
    assert text.count('href="#ref-1">[1]') == 2 and 'href="#ref-2">[2]' in text
    assert "{{NONE}}" in text


def test_references_need_urls_and_dates():
    references, problems = read_references("キー\t題\t発行\tURL\t確認日\nK\tT\tP\t\t\n")
    assert references[0].key == "K"
    assert problems == ["references.tsv の K に URL がない", "references.tsv の K に確認日がない"]


# ---- 機械の検査 ----


def test_machine_check_passes_a_good_chapter(tmp_path):
    paths = write_chapter(tmp_path)
    problems = check_chapter(
        paths, BookFileStore(paths), DESIGN, "ch01", entries(), SimulatedRenderer()
    )
    assert problems == []
    page = paths.page_path("ch01").read_text(encoding="utf-8")
    assert heading_numbers(page) == ["1.0", "1.1"]
    assert 'href="../index.html"' in page and "参考文献" in page
    assert (paths.site_dir / "index.html").exists()


def test_machine_check_finds_problems(tmp_path):
    draft = (
        DRAFT.replace("1.1　背景", "背景")
        .replace("{{AWS-DEVOPS}}。</p>\n<figure", "{{UNKNOWN}}。</p>\n<figure")
        .replace('alt="全体"', 'alt=""')
        .replace("流します", "パイプ ラインで流します")
        .replace("text-[22px]", "text-[15px]", 1)
    )
    paths = write_chapter(tmp_path, draft, FIGURE.replace("text-[16px]", "dark:text-[13px]"))
    ledger = [
        *entries(),
        LedgerEntry(**candidate("パイプライン", ["パイプ ライン"]).model_dump(), decided_in="ch01"),
    ]
    problems = check_chapter(
        paths, BookFileStore(paths), DESIGN, "ch01", ledger, SimulatedRenderer()
    )
    joined = "\n".join(problems)
    for expected in (
        "本文の出典 UNKNOWN が references.tsv にない",
        "ページに置き換わっていない {{キー}} が残っている",
        "画像の alt が空",
        "設計書の節 1.1「背景」の見出しがない",
        "本文に台帳で使わない言い方「パイプ ライン」がある",
        "本文で使わない文字の大きさ 15px がある",
        "図 fig-01-01_overview.html で使わない文字の大きさ 13px がある",
        "使わないと決めたクラス「dark:」",
    ):
        assert expected in joined, expected


def test_machine_check_needs_the_planned_figures_and_files(tmp_path):
    paths = BookPaths(tmp_path)
    assert check_chapter(
        paths, BookFileStore(paths), DESIGN, "ch01", entries(), SimulatedRenderer()
    ) == [
        "manuscript/ch01/draft.html がない",
        "manuscript/ch01/references.tsv がない",
    ]
    write_chapter(tmp_path)
    (paths.figures_dir / "fig-01-01_overview.html").rename(paths.figures_dir / "figure.html")
    problems = check_chapter(
        paths, BookFileStore(paths), DESIGN, "ch01", entries(), SimulatedRenderer()
    )
    assert "図が設計書の 1 枚に対して 0 枚しかない" in problems


def test_same_key_must_point_to_the_same_source_across_chapters(tmp_path):
    paths = write_chapter(tmp_path)
    paths.chapter_dir("ch02").mkdir()
    paths.references_path("ch02").write_text(
        REFERENCES.replace("https://aws.example/devops", "https://other.example"), encoding="utf-8"
    )
    problems = check_chapter(
        paths, BookFileStore(paths), DESIGN, "ch01", entries(), SimulatedRenderer()
    )
    assert any("AWS-DEVOPS が ch02 では別の URL" in problem for problem in problems)


# ---- 本物の書き出し（Tailwind の単体の CLI と Chromium） ----


@needs_tools("chromium", "tailwind")
def test_browser_renderer_builds_css_and_png(tmp_path):
    paths = write_chapter(tmp_path)
    problems = check_chapter(
        paths, BookFileStore(paths), DESIGN, "ch01", entries(), BrowserRenderer()
    )
    assert problems == []
    css = paths.stylesheet_path.read_text(encoding="utf-8")
    assert ".node-main" in css and "border-ink" in css
    png = paths.images_dir / "fig-01-01_overview.png"
    assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and png.stat().st_size > 5_000
    # CSS も図も変わらなければ、作り直さない
    assert BookFileStore(paths).stale_figures(BookFileStore(paths).figure_sources("ch01")) == []
    BrowserRenderer().build_stylesheet(paths)
    assert BookFileStore(paths).stale_figures(BookFileStore(paths).figure_sources("ch01")) == []
    shutil.rmtree(paths.site_dir)


def test_navigation_aligns_numbers_and_lists_the_current_chapter_sections(tmp_path):
    from evertome.generation.application.site.pages import section_headings, short_title

    assert short_title("開発と運用の壁 ― なぜ DevOps が必要なのか") == "開発と運用の壁"
    assert short_title("CI/CD を AWS で組む") == "CI/CD を AWS で組む"
    fragment, sections = section_headings(
        '<h2>1.1　背景</h2><h2 id="x">1.2　流れ</h2><h2>補足</h2>'
    )
    assert sections == [("s1-1", "1.1　背景"), ("x", "1.2　流れ")]
    assert '<h2 id="s1-1">' in fragment

    paths = write_chapter(tmp_path)
    check_chapter(paths, BookFileStore(paths), DESIGN, "ch01", entries(), SimulatedRenderer())
    page = paths.page_path("ch01").read_text(encoding="utf-8")
    nav = page[page.index("<nav") : page.index("</nav>")]
    assert 'aria-current="page"' in nav  # 今の章を目立たせる
    assert 'href="#s1-0"' in nav and 'href="#references"' in nav  # 今の章の節
    assert '<span class="w-7 shrink-0' in nav  # 番号は幅をそろえた列
    assert "第 1 章</p>" in page and "第1部" not in page


def test_citations_stay_with_the_preceding_character_and_dates_do_not_break():
    text = number_citations("定義していま{{A}}。次に{{A}}{{B}}、", ["A", "B"])
    # 出典番号が行頭に来ないよう、直前の 1 文字と直後の句読点と一緒に包む（教科書と同じ）
    link = '<sup><a class="text-main no-underline" href="#ref-1">[1]</a></sup>'
    assert f'<span class="cite-group">ま{link}。</span>' in text
    assert text.count('class="cite-group"') == 2

    from evertome.generation.application.site.pages import Reference, reference_item

    item = reference_item(
        1,
        Reference(
            "K", "題", "AWS 2025-07", ("https://a.example", "https://b.example"), "2026-11-09"
        ),
    )
    assert item.count('class="block"') == 3  # 題の行と、URL 1 つに 1 行
    assert '<span class="whitespace-nowrap">2025-07</span>' in item
    assert "（確認日：" in item


def test_every_heading_needs_a_number_and_references_are_not_written_by_hand(tmp_path):
    draft = DRAFT + "<h3>この章のまとめ</h3><p>まとめ</p><h2>1.2　参考資料</h2><ul><li>x</li></ul>"
    paths = write_chapter(tmp_path, draft)
    problems = check_chapter(
        paths, BookFileStore(paths), DESIGN, "ch01", entries(), SimulatedRenderer()
    )
    assert (
        "見出し「この章のまとめ」に番号がない（h2 は「1.2　題」、h3 は「1.2.1　題」）" in problems
    )
    assert any("本文に「1.2　参考資料」の節がある" in problem for problem in problems)


def test_every_written_chapter_page_is_rebuilt(tmp_path):
    paths = write_chapter(tmp_path)
    paths.chapter_dir("ch02").mkdir()
    paths.draft_path("ch02").write_text("<h2>2.1　次</h2><p>本文</p>", encoding="utf-8")
    old_page = paths.page_path("ch02")
    old_page.parent.mkdir(parents=True)
    old_page.write_text("古い作りのページ", encoding="utf-8")
    check_chapter(paths, BookFileStore(paths), DESIGN, "ch01", entries(), SimulatedRenderer())
    # ch01 の検査でも、原稿のあるほかの章のページを今の作りで組み直す
    assert "古い作りのページ" not in old_page.read_text(encoding="utf-8")
    assert 'aria-current="page"' in old_page.read_text(encoding="utf-8")


def test_figures_can_use_book_assets_inside_the_book(tmp_path):
    from evertome.generation.application.assets import assets_summary

    paths = BookPaths(tmp_path)
    assert assets_summary(paths) == ""
    icons = paths.assets_dir / "aws-icons"
    (icons / "Arch_Compute" / "64").mkdir(parents=True)
    (icons / "Arch_Compute" / "64" / "Arch_AWS-Lambda_64.svg").write_text(
        "<svg/>", encoding="utf-8"
    )
    (icons / "README.md").write_text(
        "AWS の公式アイコン（2026-07-31 バージョン）", encoding="utf-8"
    )
    summary = assets_summary(paths)
    assert "assets/aws-icons/（ファイル 2 個）" in summary and "2026-07-31 バージョン" in summary

    lambda_icon = (
        '<img src="../assets/aws-icons/Arch_Compute/64/Arch_AWS-Lambda_64.svg" alt="Lambda">'
    )
    figure = FIGURE.replace("全体</div>", "全体</div>" + lambda_icon)
    write_chapter(tmp_path, figure=figure)
    assert (
        check_chapter(paths, BookFileStore(paths), DESIGN, "ch01", entries(), SimulatedRenderer())
        == []
    )

    broken = figure.replace("Arch_AWS-Lambda_64.svg", "Arch_Nothing_64.svg").replace(
        "</body>", '<img src="../../outside.svg" alt=""></body>'
    )
    (paths.figures_dir / "fig-01-01_overview.html").write_text(broken, encoding="utf-8")
    problems = check_chapter(
        paths, BookFileStore(paths), DESIGN, "ch01", entries(), SimulatedRenderer()
    )
    assert any(
        "読む画像がない：../assets/aws-icons/Arch_Compute/64/Arch_Nothing_64.svg" in p
        for p in problems
    )
    assert any("本の外のファイルを読んでいる：../../outside.svg" in p for p in problems)


def test_machine_check_needs_the_required_assets_in_the_figures(tmp_path):
    asset = {
        "id": "aws-icons",
        "title": "AWS 公式アイコン",
        "purpose": "構成図",
        "source": "https://aws.amazon.com/architecture/icons/",
        "steps": ["取ってくる"],
        "files": "**/*.svg",
        "chapters": ["ch01"],
    }
    design = {**DESIGN, "outline": {**OUTLINE, "required_assets": [asset]}}
    paths = write_chapter(tmp_path)
    problems = check_chapter(
        paths, BookFileStore(paths), design, "ch01", entries(), SimulatedRenderer()
    )
    assert any("assets/aws-icons/ に置かれていない" in p for p in problems)

    icon = paths.assets_dir / "aws-icons" / "Arch_AWS-Lambda_48.svg"
    icon.parent.mkdir(parents=True)
    icon.write_text("<svg/>", encoding="utf-8")
    problems = check_chapter(
        paths, BookFileStore(paths), design, "ch01", entries(), SimulatedRenderer()
    )
    assert any("どの図も使っていない" in p for p in problems)

    figure = FIGURE.replace(
        "全体</div>",
        '全体</div><img src="../assets/aws-icons/Arch_AWS-Lambda_48.svg" alt="Lambda">',
    )
    (paths.figures_dir / "fig-01-01_overview.html").write_text(figure, encoding="utf-8")
    assert (
        check_chapter(paths, BookFileStore(paths), design, "ch01", entries(), SimulatedRenderer())
        == []
    )


@needs_tools("chromium", "tailwind")
def test_restricted_renderer_without_remote_resources(tmp_path):
    paths = write_chapter(tmp_path)
    renderer = BrowserRenderer(offline=True)
    assert not renderer.build_stylesheet(paths)
    assert not renderer.render_figures(paths, BookFileStore(paths).figure_sources("ch01"))
    assert (paths.images_dir / "fig-01-01_overview.png").read_bytes().startswith(b"\x89PNG")
