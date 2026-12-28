"""付録・表紙の本文・コードの写し：どの本でも使える組み立ての部品。"""

from pathlib import Path

from evertome.generation.application.site.pages import build_all_pages
from evertome.generation.domain.design import Outline, check_outline
from evertome.generation.domain.layout import BookPaths

REFERENCES = "キー\t題\t発行元と日付\tURL\t確認日\t補足\n"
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
    "glossary": [{"term": "ループ", "definition": "繰り返し", "first_chapter": "ch01"}],
    "appendices": [{"id": "appA", "title": "一覧"}],
}


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_book(root: Path) -> BookPaths:
    paths = BookPaths(root)
    write(
        paths.draft_path("ch01"),
        '<h2 id="s1-1">1.1　はじめに</h2><p>本文{{DOC-A}}。</p>',
    )
    write(
        paths.references_path("ch01"),
        REFERENCES + "DOC-A\t資料 A\t発行元\thttps://a.example\t2026-11-09\n",
    )
    write(
        paths.draft_path("appA"),
        "<h2>A.1　コード</h2><!--CODE-INDEX--><h2>A.2　資料</h2><!--ALL-REFERENCES-->"
        "<h2>A.3　用語</h2><!--GLOSSARY-->",
    )
    write(paths.draft_path("index"), "<p>表紙の本文</p><h2>0.1　目次</h2><!--TOC--><p>後書き</p>")
    write(paths.code_dir / "ch01" / "loop.py", '"""ループの最小の形。"""\n')
    write(paths.code_dir / "ch01" / "__pycache__" / "loop.cpython-312.pyc", "")
    return paths


def test_outline_accepts_appendices_and_checks_their_ids():
    assert check_outline(Outline.model_validate(OUTLINE)) == []
    bad = {**OUTLINE, "appendices": [{"id": "appendix-1", "title": "x"}]}
    assert any("付録の ID" in problem for problem in check_outline(Outline.model_validate(bad)))


def test_appendix_pages_cover_and_code_are_built(tmp_path):
    paths = make_book(tmp_path)
    build_all_pages(paths, OUTLINE)

    appendix_page = paths.page_path("appA").read_text(encoding="utf-8")
    assert "付録 A" in appendix_page and 'id="sA-1"' in appendix_page
    assert 'href="../code/ch01/loop.py"' in appendix_page and "ループの最小の形。" in appendix_page
    assert "資料 A" in appendix_page and "使ったページ：第 1 章　最初の章" in appendix_page
    assert (
        "<td>ループ</td><td>繰り返し</td>" in appendix_page and 'href="ch01.html"' in appendix_page
    )
    assert "<!--" not in appendix_page.split("<main", 1)[1]

    chapter_page = paths.page_path("ch01").read_text(encoding="utf-8")
    assert "次へ：付録 A　一覧" in chapter_page
    assert 'href="../chapters/appA.html"' in chapter_page  # 左の目次に付録がある

    index_page = (paths.site_dir / "index.html").read_text(encoding="utf-8")
    body = index_page.split("<main", 1)[1]
    assert body.index("表紙の本文") < body.index("付録 A　一覧") < body.index("後書き")
    assert "要約" not in body

    assert (paths.site_dir / "code" / "ch01" / "loop.py").exists()
    assert not (paths.site_dir / "code" / "ch01" / "__pycache__").exists()

    # 元から消したファイルは、次の書き出しで写しからも消える
    (paths.code_dir / "ch01" / "loop.py").unlink()
    build_all_pages(paths, OUTLINE)
    assert not (paths.site_dir / "code" / "ch01").exists()


def test_citations_point_into_the_list_of_all_references(tmp_path):
    """全章の一覧があるページでは、本文の番号もその一覧の番号。章末の一覧は重ねない。"""
    paths = make_book(tmp_path)
    draft = paths.draft_path("appA")
    write(draft, "<p>早見表{{DOC-B}}と本文{{DOC-A}}。</p>" + draft.read_text(encoding="utf-8"))
    row = "DOC-B\t資料 B\t発行元\thttps://b.example\t2026-11-09\n"
    first = paths.references_path("ch01").read_text(encoding="utf-8")
    write(paths.references_path("appA"), first + row)
    build_all_pages(paths, OUTLINE)
    page = paths.page_path("appA").read_text(encoding="utf-8")
    assert page.index('href="#ref-2">[2]') < page.index('href="#ref-1">[1]')
    assert page.count('id="ref-1"') == page.count('id="ref-2"') == 1
    assert 'id="references"' not in page and "{{" not in page
