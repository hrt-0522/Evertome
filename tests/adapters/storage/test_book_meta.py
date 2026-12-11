"""本の設定（book.json）の読み書きの口（#306）。"""

import json

from textbook_creator.adapters.storage.book_meta import BookMetaFile
from textbook_creator.common.files import write_json_atomic
from textbook_creator.domain.book import BookMeta


def test_missing_file_reads_as_none(tmp_path):
    assert BookMetaFile(tmp_path / "book.json").read() is None


def test_defaults_live_in_the_type(tmp_path):
    path = tmp_path / "book.json"
    write_json_atomic(path, {"name": "本", "simulate": False, "created_at": "2026-12-01"})
    meta = BookMetaFile(path).read()
    assert meta is not None
    assert meta.verify_code is False
    assert meta.auto_revise is True
    assert meta.verify_domains == []
    assert meta.former_ids == []


def test_update_keeps_the_file_shape_and_unknown_keys(tmp_path):
    """書き足すのは変えた項目だけ。既定値の項目や知らない項目はそのまま。"""
    path = tmp_path / "book.json"
    write_json_atomic(path, {"name": "本", "simulate": True, "created_at": "c", "future": 1})
    updated = BookMetaFile(path).update(verify_code=True)
    assert updated.verify_code is True
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "name": "本",
        "simulate": True,
        "created_at": "c",
        "future": 1,
        "verify_code": True,
    }


def test_create_writes_only_given_fields(tmp_path):
    path = tmp_path / "book" / "book.json"
    BookMetaFile(path).create(BookMeta(name="本", simulate=False, created_at="c"))
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "name": "本",
        "simulate": False,
        "created_at": "c",
    }
