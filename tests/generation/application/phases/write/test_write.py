"""実行フェーズ：作り物のセッションで、計画のあとに章を書き上げるまでを通す。"""

import dataclasses
import json
from pathlib import Path

from book_fixtures import require_icons

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import book_app, make_runner, open_book
from evertome.generation.adapters.storage.book_files import BookFileStore
from evertome.generation.adapters.storage.progress import ProgressStore
from evertome.generation.application.app import PLAN_GRAPH, WRITE_GRAPH, next_graph, respond
from evertome.generation.application.books import progress_summary
from evertome.generation.application.phases.write import simulated
from evertome.generation.domain.layout import BookPaths


def simulated_book(root: Path) -> None:
    """作り物の本にする（書き出しも作り物になる）。"""
    write_json_atomic(BookPaths(root).meta_path, {"name": "本", "simulate": True})


async def run_write(root: Path, responder=respond):
    app = dataclasses.replace(book_app(root, WRITE_GRAPH), simulation_responder=responder)
    runner = make_runner(app, simulate=True, simulate_step=0)
    return await runner.start(WRITE_GRAPH, {})


def writer_rounds(paths: BookPaths, chapter_id: str) -> list[str]:
    return sorted(path.name for path in paths.rounds_dir(chapter_id).iterdir())


async def test_start_chooses_plan_until_the_design_is_frozen(book, run_plan):
    simulated_book(book)
    assert next_graph(open_book(book)) == PLAN_GRAPH
    await run_plan(book)
    assert next_graph(open_book(book)) == WRITE_GRAPH


async def test_write_all_chapters_after_the_plan(book, run_plan):
    simulated_book(book)
    await run_plan(book)
    report = await run_write(book)
    assert (report.status, report.outcome) == ("completed", "written")

    paths = BookPaths(book)
    progress = ProgressStore(paths).progress()
    assert [chapter.status for chapter in progress.chapters] == ["passed"] * 4
    # ch02 は初回の内容の検査で誤りが出るので、2 周目で合格する
    assert writer_rounds(paths, "ch02") == ["1-1", "1-2"]
    assert writer_rounds(paths, "ch01") == ["1-1"]
    assert (paths.rounds_dir("ch02") / "1-2" / "changes.diff").exists()

    # 全章のあとに、表紙の本文を章と同じ試行で書く（#80）
    assert progress.cover.status == "passed"
    assert writer_rounds(paths, "index") == ["1-1"]
    cover_started = (paths.rounds_dir("index") / "1-1").stat().st_mtime_ns
    assert all(
        (paths.rounds_dir(chapter.id) / "1-1").stat().st_mtime_ns < cover_started
        for chapter in progress.chapters
    )

    # 書き出した本：表紙・章のページ・図の PNG
    index = (paths.site_dir / "index.html").read_text(encoding="utf-8")
    for heading in ("0.1", "0.2", "0.3"):
        assert f">{heading}" in index
    assert '<img src="images/fig-00-01_' in index
    assert 'href="chapters/ch01.html"' in index  # 目次の印が目次に差し替わる
    assert "<!--TOC-->" not in index
    assert (paths.images_dir / "fig-00-01_figure-1.png").exists()
    cover_view = progress_summary(open_book(book))["cover"]
    assert (cover_view["status"], cover_view["written"]) == ("passed", True)
    page = paths.page_path("ch01").read_text(encoding="utf-8")
    assert 'href="#ref-1">[1]</a>' in page and 'id="ref-1"' in page
    assert (paths.images_dir / "fig-01-01_figure-1.png").exists()
    # 書き出した本は読者に見せるもの。ループの中の状態（合格・これから・要確認・試行）は出さない
    for page_path in paths.site_dir.rglob("*.html"):
        text = page_path.read_text(encoding="utf-8")
        for word in ("合格", "これから", "要確認", "試行"):
            assert word not in text, f"{page_path.name} に「{word}」"

    # 台帳：用語集から始まり、ch01 の候補が入り、ch03 の矛盾した候補は入らずに残る
    entries = open_book(paths.root).ledger.entries()
    decided = {(entry.subject, entry.value, entry.decided_in) for entry in entries}
    assert ("pipeline の書き方", "パイプライン", "ch01") in decided
    assert not any(entry.decided_in == "ch03" for entry in entries)
    assert "パイプ・ライン" in paths.conflicts_path.read_text(encoding="utf-8")
    assert "台帳と矛盾" in progress.find("ch03").note


async def test_failing_chapter_is_set_aside_and_others_continue(book, run_plan):
    simulated_book(book)
    await run_plan(book)

    def strict_reviewer(options, prompt, services):
        title = options.output_format["schema"]["title"]
        output = respond(options, prompt, services)
        if title == "ContentReview" and simulated.chapter_in(prompt) == "ch01":
            output["errors"] = [
                {"location": "1.1", "problem": "誤り", "reason": "根拠", "fix": "直し方"}
            ]
        return output

    report = await run_write(book, strict_reviewer)
    assert report.outcome == "set_aside"
    progress = ProgressStore(BookPaths(book)).progress()
    chapter = progress.find("ch01")
    assert (chapter.status, chapter.attempts) == ("needs_human", 2)
    assert "内容の検査が合格にしていない" in chapter.note
    assert [c.status for c in progress.chapters[1:]] == ["passed"] * 3
    assert progress.cover.status == "passed"  # 要確認の章があっても、表紙は書く
    # 2 試行 × 2 周
    assert writer_rounds(BookPaths(book), "ch01") == ["1-1", "1-2", "2-1", "2-2"]


async def test_writer_touching_the_design_invalidates_the_round(book, run_plan):
    simulated_book(book)
    await run_plan(book)

    def rogue_writer(options, prompt, services):
        output = respond(options, prompt, services)
        if options.output_format["schema"]["title"] == "WriterReport":
            (Path(options.cwd) / "design" / "issues.md").write_text("書き換えた", encoding="utf-8")
        return output

    report = await run_write(book, rogue_writer)
    assert report.outcome == "set_aside"
    chapter = ProgressStore(BookPaths(book)).progress().find("ch01")
    assert chapter.status == "needs_human"
    assert "取り決め違反" in chapter.note


async def test_progress_is_kept_for_unchanged_chapters(book, run_plan):
    simulated_book(book)
    await run_plan(book)
    await run_write(book)
    paths = BookPaths(book)
    # 設計書のバージョンを作り直しても、中身の変わらない章の合格は残る
    design_path = BookFileStore(paths).design_versions()[-1]
    design = json.loads(design_path.read_text(encoding="utf-8"))
    design["parts"][0]["chapters"][0]["sections"][0]["title"] = "変えた節"
    write_json_atomic(paths.design_dir / "v002.json", {**design, "version": 2})
    report = await run_write(book)
    progress = ProgressStore(paths).progress()
    assert progress.design_version == "v002"
    assert report.outcome == "written"
    # ch01 は書き直した（前のバージョンの周の記録はよけてある）。ch02 はそのまま
    assert writer_rounds(paths, "ch01") == ["1-1"]
    assert (paths.write_dir / "rounds" / "ch01@v001" / "1-1" / "writer.json").exists()
    assert writer_rounds(paths, "ch02") == ["1-1", "1-2"]
    assert not (paths.write_dir / "rounds" / "ch02@v001").exists()


def test_simulated_writer_finds_the_chapter_in_the_prompt():
    assert simulated.chapter_in("今回の対象：ch03「作ってみる」") == "ch03"


async def test_reopened_chapter_tells_the_writer_why_and_lists_assets(book, run_plan):
    from types import SimpleNamespace

    from evertome.generation.adapters.storage.conversations import IntakeStore
    from evertome.generation.application.phases.write import roles

    simulated_book(book)
    await run_plan(book)
    await run_write(book)
    paths = BookPaths(book)
    store = ProgressStore(paths)
    progress = store.progress()
    chapter = progress.find("ch01")
    chapter.status, chapter.attempts, chapter.note = "todo", 0, "公式アイコンで描き直す"
    store.save_progress(progress)
    (paths.assets_dir / "aws-icons").mkdir(parents=True)
    (paths.assets_dir / "aws-icons" / "README.md").write_text("公式アイコン", encoding="utf-8")
    context = {
        "chapter_id": "ch01",
        "attempt": 1,
        "round": 1,
        "requirements": IntakeStore(paths.requirements_dir).latest(),
    }
    prompt = roles.writer_prompt(
        SimpleNamespace(project_root=book, context=context, services=open_book(book))
    )
    assert "この章を書き直す理由（いちばん先に対応する）：公式アイコンで描き直す" in prompt
    assert "## 本の素材（assets/）" in prompt and "assets/aws-icons/（ファイル 1 個）" in prompt


async def test_chapters_wait_for_missing_assets_and_come_back_when_placed(book, run_plan):
    from evertome.generation.application.assets import asset_tasks, waiting_chapters_ready

    simulated_book(book)
    await run_plan(book)
    paths = BookPaths(book)
    require_icons(paths, ["ch02"])
    [task] = asset_tasks(open_book(paths.root))
    assert not task["placed"] and task["folder"] == str(paths.assets_dir / "aws-icons")

    # 素材がないあいだ、ch02 は書かずに後回しにし、ほかの章を書く（似たもので代えない）
    report = await run_write(book)
    assert report.outcome == "set_aside"
    progress = ProgressStore(paths).progress()
    chapter = progress.find("ch02")
    assert (chapter.status, chapter.attempts, chapter.waiting_for) == ("todo", 0, ["aws-icons"])
    assert chapter.status_label == "素材待ち" and progress.waiting_count() == 1
    assert [c.status for c in progress.chapters if c.id != "ch02"] == ["passed"] * 3
    assert not paths.rounds_dir("ch02").exists()
    assert waiting_chapters_ready(open_book(paths.root)) == []

    # 置いたら、次の実行で ch02 に戻る。図が素材を使っていなければ、機械の検査が止める
    icons = paths.assets_dir / "aws-icons" / "Arch_Compute" / "48"
    icons.mkdir(parents=True)
    (icons / "Arch_AWS-Lambda_48.svg").write_text("<svg/>", encoding="utf-8")
    assert asset_tasks(open_book(paths.root))[0]["placed_files"] == 1
    assert waiting_chapters_ready(open_book(paths.root)) == ["ch02"]
    await run_write(book)
    chapter = ProgressStore(paths).progress().find("ch02")
    assert chapter.waiting_for == [] and chapter.attempts > 0
    assert "どの図も使っていない" in chapter.note


async def test_frozen_site_is_left_as_it_is(book, run_plan):
    """取り込んだ本（site_frozen）は成果物の site/ を変えず、write/site_preview/ に書き出す。"""
    write_json_atomic(
        BookPaths(book).meta_path, {"name": "本", "simulate": True, "site_frozen": True}
    )
    paths = open_book(book).paths  # 開くときに book.json の site_frozen を読む（#242）
    assert paths.site_frozen
    published_index = paths.site_dir / "index.html"
    published_index.parent.mkdir(parents=True)
    published_index.write_text("取り込んだときの表紙", encoding="utf-8")
    await run_plan(book)
    report = await run_write(book)
    assert (report.status, report.outcome) == ("completed", "written")

    assert published_index.read_text(encoding="utf-8") == "取り込んだときの表紙"
    assert sorted(path.name for path in paths.site_dir.iterdir()) == ["index.html"]
    preview_dir = paths.write_dir / "site_preview"
    assert paths.page_path("ch01") == preview_dir / "chapters" / "ch01.html"
    assert paths.page_path("ch01").exists()
    assert (preview_dir / "index.html").exists()
    assert (preview_dir / "images" / "fig-01-01_figure-1.png").exists()


def test_writer_uses_the_number_of_the_chapter_in_the_design(book, run_plan):
    """差し込んだ章（ID は ch03、2 番目）なら、見出しは 2、図のファイルは ID の 03（#60）。"""
    from evertome.generation.application.checks import chapter_plan
    from evertome.generation.application.phases.write.prompts import writer_prompt

    design = {
        "outline": {
            "title": "本",
            "summary": "",
            "parts": [
                {
                    "id": "p1",
                    "title": "部",
                    "chapters": [
                        {"id": "ch01", "title": "一", "scope": ""},
                        {"id": "ch03", "title": "差し込んだ章", "scope": ""},
                    ],
                }
            ],
        },
        "parts": [],
    }
    prompt = writer_prompt(
        {"title": "本"}, design, chapter_plan(design, "ch03"), "", 1, 1, 3, {}, "check"
    )
    assert "この章は第 2 章" in prompt
    assert '<h2 id="s2-…">' in prompt
    assert "figures/fig-03-01_overview.html" in prompt


async def test_a_cover_that_already_exists_is_not_rewritten(book, run_plan):
    """取り込んだ本などで表紙の本文が既にあれば、書き直さずに合格として扱う（#80）。"""
    simulated_book(book)
    await run_plan(book)
    paths = BookPaths(book)
    paths.chapter_dir("index").mkdir(parents=True)
    paths.draft_path("index").write_text("<h2>0.1　手で書いた表紙</h2>", encoding="utf-8")
    report = await run_write(book)
    assert report.outcome == "written"
    cover = ProgressStore(paths).progress().cover
    assert cover.status == "passed"
    assert "既にあった" in cover.note
    assert not paths.rounds_dir("index").exists()
    assert paths.draft_path("index").read_text(encoding="utf-8") == "<h2>0.1　手で書いた表紙</h2>"


async def test_a_failing_cover_is_set_aside(book, run_plan):
    simulated_book(book)
    await run_plan(book)

    def strict_on_cover(options, prompt, services):
        output = respond(options, prompt, services)
        if options.output_format["schema"]["title"] == "ContentReview" and (
            simulated.chapter_in(prompt) == "index"
        ):
            output["errors"] = [
                {"location": "0.1", "problem": "誤り", "reason": "根拠", "fix": "直し方"}
            ]
        return output

    report = await run_write(book, strict_on_cover)
    assert report.outcome == "set_aside"
    progress = ProgressStore(BookPaths(book)).progress()
    assert (progress.cover.status, progress.cover.attempts) == ("needs_human", 2)
    assert [chapter.status for chapter in progress.chapters] == ["passed"] * 4


def test_simulated_writer_finds_the_cover_in_the_prompt():
    assert simulated.chapter_in("今回の対象：index「表紙の本文」。ch01 から ch04 まで") == "index"
    assert simulated.chapter_in("## 今回の対象\n\nindex の**初回の検査**です。ch02") == "index"
    assert simulated.chapter_in("今回の対象：ch03「題」") == "ch03"


async def test_the_machine_check_of_the_cover_needs_its_sections_a_figure_and_the_toc(
    book, run_plan
):
    from evertome.generation.application.checks import machine_check

    simulated_book(book)
    await run_plan(book)
    paths = BookPaths(book)
    paths.chapter_dir("index").mkdir(parents=True)
    paths.draft_path("index").write_text(
        '<h2 id="s0-1">0.1　本書の構成と読み方</h2><p>本文{{SIM-REF}}</p>', encoding="utf-8"
    )
    paths.references_path("index").write_text(
        "キー\t題\t発行元と日付\tURL\t確認日\t補足\n"
        "SIM-REF\t資料\t発行元\thttps://example.com/simulated\t2026-11-23\t\n",
        encoding="utf-8",
    )
    problems = "\n".join(machine_check(open_book(book), "index"))
    assert "0.2" in problems and "0.3" in problems  # 表紙の節がない
    assert "図が設計書の 1 枚に対して 0 枚" in problems
    assert "<!--TOC-->" in problems


async def test_review_returns_design_problem_to_owner_without_rewriting(book, run_plan):
    simulated_book(book)
    await run_plan(book)

    def reviewer(options, prompt, services):
        output = respond(options, prompt, services)
        if (
            options.output_format["schema"]["title"] == "ContentReview"
            and simulated.chapter_in(prompt) == "ch01"
        ):
            output["errors"] = [
                dict(
                    location="1.1",
                    problem="【設計】選択肢から答えが分かる",
                    reason="正答だけ説明つき",
                    fix="全て同じ形式にする",
                )
            ]
        return output

    assert (await run_write(book, reviewer)).outcome == "set_aside"
    assert writer_rounds(BookPaths(book), "ch01") == ["1-1"]
    chapter = open_book(book).progress.progress().find("ch01")
    assert chapter.status == "needs_human" and "選択肢から答え" in chapter.note
    details = {}

    def plan(options, prompt, services):
        result = respond(options, prompt, services)
        if options.output_format["schema"]["title"] == "PartDetail":
            details[result["part_id"]] = prompt
        return result

    assert (await run_plan(book, plan)).outcome == "set_aside"  # 未変更の案を採用しない
    assert "全て同じ形式にする" in details["p1"]
    assert "p2" not in details  # 対象外の部を再生成しない
