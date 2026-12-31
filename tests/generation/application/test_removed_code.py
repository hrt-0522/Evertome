"""名前を変えたあとの古いコードを、書く役の報告に従って道具が消す（#774）。"""

import pytest
from generation.application.test_review_returns import run

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.app import respond as simulated_respond
from evertome.generation.application.chapter_code import remove_unused_code
from evertome.generation.domain.layout import BookPaths


def design(*files):
    detail = {"chapter_id": "ch05", "code": [{"file": name} for name in files]}
    return {"parts": [{"chapters": [detail]}]}


@pytest.fixture
def paths(tmp_path):
    book = BookPaths(tmp_path)
    for name in (
        "ch05/ex05.py",
        "ch05/node.py",
        "ch05/remove_node.py",
        "ch05/RUN_LOG.md",
        "ch06/ex06.py",
    ):
        file = book.code_dir / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("pass\n", encoding="utf-8")
    book.draft_path("ch05").parent.mkdir(parents=True)
    book.draft_path("ch05").write_text("<p>答え（remove_node.py）</p>", encoding="utf-8")
    return book


def test_only_old_code_of_its_own_pages_is_removed(paths):
    asked = [
        "code/ch05/ex05.py",
        "code/ch05/node.py",  # 新しい名前の一部と同じでも、使っているとは数えない
        "code/ch05/remove_node.py",  # 本文がまだ使っている
        "code/ch05/RUN_LOG.md",
        "code/ch05/../ch06/ex06.py",
        "code/ch06/ex06.py",  # 受け持ちでない章
        "manuscript/ch05/draft.html",
        "code/ch05/none.py",
    ]
    assert remove_unused_code(paths, design(), ["ch05"], asked) == asked[:2]
    assert not (paths.code_dir / "ch05/ex05.py").exists()
    assert (paths.code_dir / "ch05/remove_node.py").exists()
    assert (paths.code_dir / "ch05/RUN_LOG.md").exists()
    assert (paths.code_dir / "ch06/ex06.py").exists()
    assert paths.draft_path("ch05").exists()


def test_code_the_design_still_names_is_kept(paths):
    """設計が古い名前のままなら、設計が直るまで残す（消すと機械の検査で落ちる）。"""
    asked = ["code/ch05/ex05.py"]
    assert remove_unused_code(paths, design("ex05.py"), ["ch05"], asked) == []
    assert (paths.code_dir / "ch05/ex05.py").exists()


async def test_writer_and_fixer_reports_remove_old_code(book, run_plan):
    await run_plan(book)
    services = open_book(book)
    prompts = {}

    def respond(options, prompt, book_services):
        data = simulated_respond(options, prompt, book_services)
        title = options.output_format["schema"]["title"]
        if title in ("WriterReport", "RevisionFixerReport") and title not in prompts:
            prompts[title] = prompt
            folder = book_services.paths.code_dir / "ch01"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"old_{title}.py").write_text("pass\n", encoding="utf-8")
            data["removed_files"] = [f"code/ch01/old_{title}.py"]
        return data

    assert (await run(book, "write", respond)).outcome == "written"
    services.finish.mark_completed()
    services.revisions.add("human", ["ch01"], "説明を短く")
    assert (await run(book, "revise", respond)).outcome == "fixed"
    assert not list((services.paths.code_dir / "ch01").glob("old_*"))
    assert set(prompts) == {"WriterReport", "RevisionFixerReport"}
    assert all("removed_files" in prompt for prompt in prompts.values())
