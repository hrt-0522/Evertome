"""要件定義の資料（人が画面から置くファイル）の名前と種類（#71）。"""

import pytest

from evertome.generation.domain.resources import check_resource_name, resource_kind


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("guide.pdf", "guide.pdf"),
        ("  試験ガイド v1.1.pdf ", "試験ガイド v1.1.pdf"),
        ("C:\\Users\\me\\guide.pdf", "guide.pdf"),  # ブラウザによってはパスごと送ってくる
        ("dir/guide.pdf", "guide.pdf"),
        ("ガイド.pdf", "ガイド.pdf"),  # Mac の分解された濁点（NFD）を、合成した形（NFC）にそろえる
    ],
)
def test_names_are_reduced_to_a_plain_file_name(given, expected):
    assert check_resource_name(given) == expected


@pytest.mark.parametrize("given", ["", "  ", ".", "..", ".hidden", "a\x00b", "x" * 201])
def test_names_that_cannot_be_a_file_are_refused(given):
    with pytest.raises(ValueError):
        check_resource_name(given)


@pytest.mark.parametrize(
    ("name", "head", "kind"),
    [
        ("guide.PDF", b"%PDF-1.7", "pdf"),
        ("figure.png", b"\x89PNG", "image"),
        ("photo.JPG", b"\xff\xd8", "image"),
        ("notes.md", "# 見出し".encode(), "text"),
        ("page.html", b"<html></html>", "text"),
        ("data", b"plain words", "text"),  # 拡張子がなくても、文字なら読める
        ("book.docx", b"PK\x03\x04\x00\x00", "other"),
        ("broken.txt", b"\xff\xfe\x00\x00", "other"),
    ],
)
def test_kind_comes_from_the_extension_and_the_first_bytes(name, head, kind):
    assert resource_kind(name, head) == kind
