"""壊れない書き込み（write_json_atomic）。"""

import json
import multiprocessing
import os

import pytest
from process_workers import write_many

from textbook_creator.common import files
from textbook_creator.common.files import read_json, write_json_atomic


def test_writes_json_and_leaves_no_temporary_file(tmp_path):
    path = tmp_path / "state" / "items.json"
    write_json_atomic(path, {"items": ["一つ目"]})
    assert read_json(path) == {"items": ["一つ目"]}
    assert sorted(entry.name for entry in path.parent.iterdir()) == ["items.json"]


def test_temporary_name_changes_every_write_and_carries_the_process(tmp_path, monkeypatch):
    sources = []
    real_replace = os.replace

    def recording_replace(source, destination):
        sources.append(os.fspath(source))
        real_replace(source, destination)

    monkeypatch.setattr(files.os, "replace", recording_replace)
    path = tmp_path / "items.json"
    for number in range(3):
        write_json_atomic(path, {"number": number})
    assert len(set(sources)) == 3  # 同じ名前を使い回さない
    assert all(f".items.json.{os.getpid()}." in source for source in sources)


def test_failed_replace_keeps_the_old_file_and_removes_the_temporary(tmp_path, monkeypatch):
    path = tmp_path / "items.json"
    write_json_atomic(path, {"version": 1})

    def broken_replace(source, destination):
        raise OSError("置き換えに失敗した")

    monkeypatch.setattr(files.os, "replace", broken_replace)
    with pytest.raises(OSError):
        write_json_atomic(path, {"version": 2})
    assert read_json(path) == {"version": 1}
    assert sorted(entry.name for entry in tmp_path.iterdir()) == ["items.json"]


def test_two_processes_writing_the_same_file_never_leave_it_broken(tmp_path):
    """前は一時ファイルの名前が固定で、2 つのプロセスが同時に書くと中身が混ざって壊れた。"""
    path = tmp_path / "items.json"
    writers = [
        multiprocessing.Process(target=write_many, args=(str(path), writer, 300))
        for writer in (1, 2)
    ]
    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join(timeout=60)
        assert writer.exitcode == 0
    data = json.loads(path.read_text(encoding="utf-8"))  # 壊れていれば読めない
    assert data["writer"] in (1, 2) and data["number"] == 299
    assert sorted(entry.name for entry in tmp_path.iterdir()) == ["items.json"]


def test_file_stamps_skip_excluded_files_and_folders(tmp_path):
    from pathlib import Path

    from textbook_creator.common.files import changed_stamps, file_stamps

    write = tmp_path / "write"
    (write / "rounds").mkdir(parents=True)
    (write / "progress.json").write_text("{}")
    (write / "ledger.json").write_text("{}")
    (write / "rounds" / "a.json").write_text("{}")
    (tmp_path / "book.json").write_text("{}")
    excluded = [write / "ledger.json", tmp_path / "book.json"]

    before = file_stamps([write, tmp_path / "book.json"], excluding=excluded)
    assert sorted(Path(name).name for name in before) == ["a.json", "progress.json"]

    os.utime(write / "ledger.json", (1, 1))  # 人が画面で書き換えた
    os.utime(write / "progress.json", (1, 1))  # 守るファイルが変わった
    (write / "rounds" / "b.json").write_text("{}")  # 足された
    after = file_stamps([write, tmp_path / "book.json"], excluding=excluded)
    changed = sorted(Path(name).name for name in changed_stamps(before, after))
    assert changed == ["b.json", "progress.json"]
