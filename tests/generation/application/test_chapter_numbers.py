"""表示する章番号は、章の ID ではなく設計書の並び順から作る（#60、#47 の D0）。

新しい章（ch03）を、第 1 章と ch02 のあいだに差し込んだ設計書で試す。
"""

from book_fixtures import write_text, write_two_chapter_book

from evertome.common.files import read_json, write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.revisions import revision_pages
from evertome.generation.application.site.pages import chapter_links, kind_label, page_label
from evertome.generation.domain.design import Outline, PartDetail, chapter_numbers, check_part


def inserted_outline() -> dict:
    return {
        "title": "本",
        "summary": "",
        "parts": [
            {
                "id": "p1",
                "title": "第 1 部",
                "goal": "",
                "chapters": [
                    {"id": "ch01", "title": "一", "scope": ""},
                    {"id": "ch03", "title": "差し込んだ章", "scope": ""},
                ],
            },
            {
                "id": "p2",
                "title": "第 2 部",
                "goal": "",
                "chapters": [{"id": "ch02", "title": "二", "scope": ""}],
            },
        ],
        "appendices": [{"id": "appA", "title": "付録"}],
    }


def book_with_inserted_chapter(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    design_path = paths.design_dir / "v001.json"
    design = read_json(design_path)
    design["outline"] = inserted_outline()
    write_json_atomic(design_path, design)
    write_text(paths.draft_path("ch03"), "<p>本文</p>")
    return paths


def test_numbers_follow_the_order_of_the_design():
    assert chapter_numbers(inserted_outline()) == {"ch01": 1, "ch03": 2, "ch02": 3}


def test_pages_to_revise_are_named_by_order(tmp_path):
    paths = book_with_inserted_chapter(tmp_path)
    labels = {page["id"]: page["label"] for page in revision_pages(open_book(paths.root))}
    assert labels["ch03"] == "第 2 章　差し込んだ章"
    assert labels["ch02"] == "第 3 章　二"
    assert labels["appA"] == "付録 A　付録"


def test_pages_to_revise_carry_kind_number_and_title(tmp_path):
    """英語の画面が自分で名前を作れるよう、種類・番号・題も返す（#440）。"""
    paths = book_with_inserted_chapter(tmp_path)
    pages = {page["id"]: page for page in revision_pages(open_book(paths.root))}
    assert pages["index"] == {
        "id": "index",
        "label": "表紙",
        "kind": "cover",
        "number": None,
        "title": None,
    }
    assert pages["ch03"]["kind"] == "chapter"
    assert (pages["ch03"]["number"], pages["ch03"]["title"]) == ("2", "差し込んだ章")
    assert (pages["appA"]["kind"], pages["appA"]["number"], pages["appA"]["title"]) == (
        "appendix",
        "A",
        "付録",
    )


def test_book_pages_are_named_by_order(tmp_path):
    paths = book_with_inserted_chapter(tmp_path)
    links = {link.id: link for link in chapter_links(paths, inserted_outline())}
    assert page_label(links["ch03"]) == "第 2 章　差し込んだ章"
    assert kind_label(links["ch02"]) == "第 3 章"
    assert kind_label(links["appA"]) == "付録 A"


def test_section_ids_must_start_with_the_number_of_the_chapter():
    outline = Outline.model_validate(
        {
            **inserted_outline(),
            "glossary": [],
            "required_assets": [],
        }
    )

    def detail(section_id: str) -> PartDetail:
        return PartDetail.model_validate(
            {
                "part_id": "p1",
                "chapters": [
                    {
                        "chapter_id": "ch01",
                        "sections": [{"id": "1.1", "title": "節", "points": ["a"]}],
                        "acceptance": ["読める"],
                    },
                    {
                        "chapter_id": "ch03",
                        "sections": [{"id": section_id, "title": "節", "points": ["a"]}],
                        "acceptance": ["読める"],
                    },
                ],
            }
        )

    assert check_part(outline, detail("2.1")) == []
    problems = check_part(outline, detail("3.1"))
    assert any("ch03" in problem and "2." in problem for problem in problems)
