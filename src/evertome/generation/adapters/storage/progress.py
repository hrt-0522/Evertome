"""実行フェーズのファイルの読み書き。

- ProgressStore：章の進み具合（write/progress.json）
- RoundsStore とその子：周ごとの記録と、書く前の写しと差分。置き場所だけが違う
  （実行の章：ChapterRounds、修正項目：RevisionRounds、仕上げ：FinishSnapshot）

進み具合と周の記録は別のもの（#137）。写しと差分を使う修正・仕上げが、進み具合の読み書きを
持たないように分けている。

進み具合を書き換えるのはループのコードだけにする。エージェントには書かせない
（「終わった」と自己申告で書き換えられないようにするため）。
"""

import difflib
import hashlib
import shutil
from pathlib import Path
from typing import Any

from evertome.common.files import read_json, write_json_atomic
from evertome.generation.adapters.storage.book_files import BookFileStore
from evertome.generation.domain.book import Progress
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.node_notes import Note, note


def round_name(attempt: int, round_number: int) -> str:
    return f"{attempt}-{round_number}"


class ProgressStore:
    """章の進み具合（write/progress.json）。"""

    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

    def progress(self) -> Progress | None:
        data = read_json(self.paths.progress_path)
        return Progress.model_validate(data) if data else None

    def save_progress(self, progress: Progress) -> None:
        write_json_atomic(self.paths.progress_path, progress.model_dump())


class RoundsStore:
    """周ごとの記録と、書く前の写しと差分。置き場所（round_dir）と対象（materials）は子が決める。

    ここでは実行の章の置き場所（write/rounds/<章>/<試行>-<周>/）と、章の原稿・図・コードを使う。
    """

    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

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

    # ---- 書く前の写しと差分（再検査の範囲） ----

    def materials(self, chapter_id: str) -> list[Path]:
        """書く前の写しと差分の対象（章の原稿・図・コード）。修正フェーズは複数のページに広げる。"""
        return BookFileStore(self.paths).chapter_materials(chapter_id)

    def snapshot(self, chapter_id: str, attempt: int, round_number: int) -> None:
        before_dir = self.round_dir(chapter_id, attempt, round_number) / "before"
        if before_dir.exists():
            shutil.rmtree(before_dir)
        for path in self.materials(chapter_id):
            target = before_dir / path.relative_to(self.paths.root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)

    def write_diff(self, chapter_id: str, attempt: int, round_number: int) -> tuple[Path, Note]:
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
        return diff_path, changed_files(changed)


class ChapterRounds(RoundsStore):
    """実行フェーズの章ごとの周の記録（write/rounds/<章>/）。"""

    def earlier_review(self, chapter_id: str, name: str) -> dict[str, Any] | None:
        """前の試行の最後の判定。設計が変わってよけた記録しかなければ、新しいほうから探す。"""
        if found := self.latest_round_file(chapter_id, name):
            return found
        rounds = self.paths.rounds_dir(chapter_id)
        for aside in sorted(rounds.parent.glob(f"{chapter_id}@*"), reverse=True):
            if found := self.latest_round_file(aside.name, name):
                return found
        return None

    def set_aside_rounds(self, chapter_id: str, design_version: str) -> None:
        """設計書が変わって書き直す章の、前のバージョンの周の記録をよけておく（上書きしない）。"""
        rounds_dir = self.paths.rounds_dir(chapter_id)
        if rounds_dir.exists():
            target = rounds_dir.with_name(f"{chapter_id}@{design_version}")
            shutil.rmtree(target, ignore_errors=True)
            rounds_dir.rename(target)


def read_lines(path: Path | None) -> list[str]:
    if path is None:
        return []
    try:
        return path.read_text(encoding="utf-8").splitlines(keepends=True)
    except UnicodeDecodeError:  # 画像などは中身の印で比べる
        return [hashlib.sha256(path.read_bytes()).hexdigest() + "\n"]


class FinishSnapshot(RoundsStore):
    """仕上げエージェントが直す前の写しと差分（finish/before、finish/changes.diff）。全ページにわたる。"""

    def round_dir(self, chapter_id: str, attempt: int, round_number: int) -> Path:
        return self.paths.finish_dir

    def materials(self, chapter_id: str) -> list[Path]:
        files = BookFileStore(self.paths)
        return files.page_materials(files.all_pages())


class RevisionRounds(RoundsStore):
    """修正項目ごとの周の記録（revise/rounds/<項目>/）。写しと差分は、直すページすべてにわたる。"""

    def __init__(self, paths: BookPaths, pages: list[str]) -> None:
        super().__init__(paths)
        self.pages = pages

    def round_dir(self, chapter_id: str, attempt: int, round_number: int) -> Path:
        return self.paths.revision_rounds_dir(chapter_id) / f"{attempt}-{round_number}"

    def materials(self, chapter_id: str) -> list[Path]:
        return BookFileStore(self.paths).page_materials(self.pages)


def changed_files(changed: list[str]) -> Note:
    """変えたファイルの数と名前（6 個まで）。"""
    if not changed:
        return note("files_changed_none")
    code = "files_changed_more" if len(changed) > 6 else "files_changed"
    return note(code, count=len(changed), files=changed[:6])
