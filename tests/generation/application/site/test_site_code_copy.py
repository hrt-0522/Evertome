"""本のページのコードブロックに付ける「コピー」のボタン。"""

from pathlib import Path

from evertome.generation.application.site.pages import build_all_pages
from evertome.generation.domain.layout import BookPaths

OUTLINE = {
    "title": "本",
    "summary": "要約",
    "parts": [
        {
            "id": "p1",
            "title": "第 1 部",
            "goal": "",
            "chapters": [{"id": "ch01", "title": "最初の章", "scope": ""}],
        }
    ],
}

CODE = '<pre class="overflow-x-auto"><code>print("a &lt; b")\n</code></pre>'


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_book(root: Path) -> BookPaths:
    paths = BookPaths(root)
    write(
        paths.draft_path("ch01"),
        f"<h2>1.1　はじめに</h2><p>文中の <code>uv sync</code> はそのまま。</p>{CODE}{CODE}",
    )
    write(paths.draft_path("index"), f"<p>表紙の本文</p>{CODE}")
    return paths


def test_each_code_block_gets_a_copy_button(tmp_path):
    paths = make_book(tmp_path)
    build_all_pages(paths, OUTLINE)
    page = paths.page_path("ch01").read_text(encoding="utf-8")

    # ブロックごとに 1 つ。コードの中身は変えない
    assert page.count('<div class="code-block">') == 2
    assert page.count('class="code-copy"') == 2
    assert page.count(CODE) == 2
    # 文中のコードには付けない
    assert "<code>uv sync</code> はそのまま" in page
    # スクリプトは本の中に置いたものを読む（オフラインでも動く）
    assert '<script src="../assets/copy-code.js" defer></script>' in page


def test_cover_page_and_script_file(tmp_path):
    paths = make_book(tmp_path)
    build_all_pages(paths, OUTLINE)
    cover = (paths.build_dir / "index.html").read_text(encoding="utf-8")

    assert cover.count('class="code-copy"') == 1
    assert '<script src="assets/copy-code.js" defer></script>' in cover
    script = paths.stylesheet_path.parent / "copy-code.js"
    assert script.exists()
    assert "clipboard" in script.read_text(encoding="utf-8")
