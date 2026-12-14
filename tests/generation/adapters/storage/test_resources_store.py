"""要件定義の資料の置き場（requirements/resources/）と、読める形にする処理（#71）。"""

import os

import pytest
from pdf_fixtures import make_pdf

from evertome.generation.adapters.storage.resources import ResourceStore


def test_a_pdf_is_turned_into_text_the_agent_can_read(tmp_path):
    store = ResourceStore(tmp_path)
    resource = store.save("guide.pdf", make_pdf(["Exam Guide Version 1.1", "Domain 2"]))

    assert (resource.kind, resource.readable, resource.pages) == ("pdf", True, 2)
    assert (tmp_path / "resources" / "guide.pdf").exists()
    text = (tmp_path / resource.read_path).read_text(encoding="utf-8")
    assert "Exam Guide Version 1.1" in text and "Domain 2" in text
    assert "--- 1 ページ ---" in text  # ページの区切りが分かる
    assert [item.name for item in store.resources()] == ["guide.pdf"]


def test_pages_without_text_are_reported(tmp_path):
    resource = ResourceStore(tmp_path).save("mixed.pdf", make_pdf(["Text", ""]))
    assert resource.readable and resource.empty_pages == 1
    assert "1 ページは文字を取り出せませんでした" in resource.note

    scanned = ResourceStore(tmp_path).save("scan.pdf", make_pdf(["", ""]))
    assert not scanned.readable and scanned.read_path is None
    assert "文字を取り出せませんでした" in scanned.note


def test_a_broken_pdf_is_kept_but_marked_unreadable(tmp_path):
    resource = ResourceStore(tmp_path).save("broken.pdf", b"%PDF-1.4 not really")
    assert resource.kind == "pdf" and not resource.readable
    assert "開けませんでした" in resource.note


def test_text_images_and_other_files(tmp_path):
    store = ResourceStore(tmp_path)
    text = store.save("notes.md", "# 見出し\n本文".encode())
    image = store.save("figure.png", b"\x89PNG\r\n\x1a\n")
    other = store.save("book.docx", b"PK\x03\x04\x00\x00")

    assert (text.readable, text.read_path) == (True, "resources/notes.md")
    assert (image.kind, image.readable, image.read_path) == ("image", True, "resources/figure.png")
    assert other.kind == "other" and not other.readable
    assert [item.name for item in store.resources()] == ["book.docx", "figure.png", "notes.md"]


def test_placing_the_same_name_again_replaces_it(tmp_path):
    store = ResourceStore(tmp_path)
    store.save("guide.pdf", make_pdf(["Version 1.0"]))
    resource = store.save("guide.pdf", make_pdf(["Version 1.1"]))
    text = (tmp_path / resource.read_path).read_text(encoding="utf-8")
    assert "Version 1.1" in text and "Version 1.0" not in text


def test_files_placed_by_hand_are_read_when_listed(tmp_path):
    """画面を通さずに置かれた PDF（今までの本）も、一覧を作るときに読める形にする。"""
    folder = tmp_path / "resources"
    folder.mkdir()
    (folder / "old.pdf").write_bytes(make_pdf(["Placed by hand"]))
    (folder / ".DS_Store").write_bytes(b"\x00")
    [resource] = ResourceStore(tmp_path).resources()
    assert resource.readable and "Placed by hand" in (tmp_path / resource.read_path).read_text(
        encoding="utf-8"
    )

    # 置き直されたら（中身が変わったら）読み直す
    (folder / "old.pdf").write_bytes(make_pdf(["Replaced by hand"]))
    os.utime(folder / "old.pdf", ns=(1, 1))
    [resource] = ResourceStore(tmp_path).resources()
    assert "Replaced by hand" in (tmp_path / resource.read_path).read_text(encoding="utf-8")


def test_remove_takes_away_the_file_and_its_text(tmp_path):
    store = ResourceStore(tmp_path)
    resource = store.save("guide.pdf", make_pdf(["x"]))
    store.remove("guide.pdf")
    assert store.resources() == []
    assert not (tmp_path / resource.read_path).exists()
    with pytest.raises(KeyError):
        store.remove("guide.pdf")
