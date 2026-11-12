"""実行フェーズのファイルの読み書き（進み具合・周ごとの記録・書く前の写しと差分）。

進み具合を書き換えるのはループのコードだけにする。エージェントには書かせない
（「終わった」と自己申告で書き換えられないようにするため）。

書く前の写しと差分の取り方は、修正フェーズ（RevisionRounds：revise/rounds/<項目>/）と
仕上げ（FinishSnapshot：finish/before/）でも同じものを使う。
"""

import difflib
import hashlib
import shutil
from pathlib import Path
from typing import Any

from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.book import Progress
from textbook_creator.domain.layout import BookPaths


def round_name(attempt: int, round_number: int) -> str:
    return f"{attempt}-{round_number}"


class WriteStore:
    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

    # ---- 進み具合 ----

    def progress(self) -> Progress | None:
        data = read_json(self.paths.progress_path)
        return Progress.model_validate(data) if data else None

    def save_progress(self, progress: Progress) -> None:
        write_json_atomic(self.paths.progress_path, progress.model_dump())

    # ---- 周ごとの記録 ----

    def round_dir(self, chapter_id: str, attempt: int, round_number: int) -> Path:
        return self.paths.rounds_dir(chapter_id) / round_name(attempt, round_number)

    def save_round_file(
        self, chapter_id: str, attempt: int, round_number: int, name: str, data: dict[str, Any]
    ) -> Path:
        path = self.round_dir(chapter_id, attempt, round_number) / f"{name}.json"
        write_json_atomic(path, data)
        return path

    def round_file(
        self, chapter_id: str, attempt: int, round_number: int, name: str
    ) -> dict[str, Any] | None:
        return read_json(self.round_dir(chapter_id, attempt, round_number) / f"{name}.json")

    def latest_round_file(self, chapter_id: str, name: str) -> dict[str, Any] | None:
        """いちばん新しい周のファイル（前の試行も含む）。"""
        rounds_dir = self.paths.rounds_dir(chapter_id)
        if not rounds_dir.exists():
            return None
        names = sorted(
            (path.name for path in rounds_dir.iterdir() if (path / f"{name}.json").exists()),
            key=lambda text: tuple(int(part) for part in text.split("-")),
        )
        return read_json(rounds_dir / names[-1] / f"{name}.json") if names else None

    def set_aside_rounds(self, chapter_id: str, design_version: str) -> None:
        """設計書が変わって書き直す章の、前の版の周の記録をよけておく（上書きしない）。"""
        rounds_dir = self.paths.rounds_dir(chapter_id)
        if rounds_dir.exists():
            target = rounds_dir.with_name(f"{chapter_id}@{design_version}")
            shutil.rmtree(target, ignore_errors=True)
            rounds_dir.rename(target)

    # ---- 書く前の写しと差分（再検査の範囲） ----

    def materials(self, chapter_id: str) -> list[Path]:
        """書く前の写しと差分の対象（章の原稿・図・コード）。修正フェーズは複数のページに広げる。"""
        return self.paths.chapter_materials(chapter_id)

    def snapshot(self, chapter_id: str, attempt: int, round_number: int) -> None:
        before_dir = self.round_dir(chapter_id, attempt, round_number) / "before"
        if before_dir.exists():
            shutil.rmtree(before_dir)
        for path in self.materials(chapter_id):
            target = before_dir / path.relative_to(self.paths.root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)

    def write_diff(self, chapter_id: str, attempt: int, round_number: int) -> tuple[Path, str]:
        """書く前の写しと今の原稿の差分を changes.diff に書き、要約を返す。"""
        round_dir = self.round_dir(chapter_id, attempt, round_number)
        before_dir = round_dir / "before"
        before = {
            path.relative_to(before_dir).as_posix(): path
            for path in before_dir.rglob("*")
            if path.is_file()
        }
        after = {
            path.relative_to(self.paths.root).as_posix(): path
            for path in self.materials(chapter_id)
        }
        lines: list[str] = []
        changed: list[str] = []
        for name in sorted(before.keys() | after.keys()):
            old = read_lines(before.get(name))
            new = read_lines(after.get(name))
            if old == new:
                continue
            changed.append(name)
            lines += difflib.unified_diff(old, new, f"a/{name}", f"b/{name}")
        diff_path = round_dir / "changes.diff"
        diff_path.parent.mkdir(parents=True, exist_ok=True)
        diff_path.write_text("".join(lines), encoding="utf-8")
        summary = f"変えたファイル {len(changed)} 個" + (
            f"（{'、'.join(changed[:6])}{' ほか' if len(changed) > 6 else ''}）" if changed else ""
        )
        return diff_path, summary


def read_lines(path: Path | None) -> list[str]:
    if path is None:
        return []
    try:
        return path.read_text(encoding="utf-8").splitlines(keepends=True)
    except UnicodeDecodeError:  # 画像などは中身の印で比べる
        return [hashlib.sha256(path.read_bytes()).hexdigest() + "\n"]


def progress_summary(paths: BookPaths) -> dict[str, Any] | None:
    """画面に出す、実行フェーズの進み具合（なければ None）。"""
    progress = WriteStore(paths).progress()
    if progress is None:
        return None
    return {
        "design_version": progress.design_version,
        "counts": progress.counts(),
        "waiting": progress.waiting_count(),
        "chapters": [
            {
                "id": chapter.id,
                "title": chapter.title,
                "part_id": chapter.part_id,
                "status": chapter.status,
                "status_label": chapter.status_label,
                "attempts": chapter.attempts,
                "note": chapter.note,
                "waiting_for": chapter.waiting_for,
                "page": paths.published_page_path(chapter.id).exists(),
            }
            for chapter in progress.chapters
        ],
        "site": (paths.site_dir / "index.html").exists(),
        "conflicts": paths.conflicts_path.exists(),
    }


class FinishSnapshot(WriteStore):
    """仕上げエージェントが直す前の写しと差分（finish/before、finish/changes.diff）。全ページにわたる。"""

    def round_dir(self, chapter_id: str, attempt: int, round_number: int) -> Path:
        return self.paths.finish_dir

    def materials(self, chapter_id: str) -> list[Path]:
        return self.paths.page_materials(self.paths.all_pages())


class RevisionRounds(WriteStore):
    """修正項目ごとの周の記録（revise/rounds/<項目>/）。写しと差分は、直すページすべてにわたる。"""

    def __init__(self, paths: BookPaths, pages: list[str]) -> None:
        super().__init__(paths)
        self.pages = pages

    def round_dir(self, chapter_id: str, attempt: int, round_number: int) -> Path:
        return self.paths.revision_rounds_dir(chapter_id) / f"{attempt}-{round_number}"

    def materials(self, chapter_id: str) -> list[Path]:
        return self.paths.page_materials(self.pages)
