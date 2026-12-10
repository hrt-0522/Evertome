"""本のフォルダの変化を見分ける印を集める（#150。約束は domain/ports.py の ChangeProbe）。

ファイルの中身は読まず、更新時刻と大きさだけを見る（1 秒ごとに全部の本を見回すので軽くする）。
実行は新しいものから RECENT_RUNS 個だけ見る（古い実行は、もう書き換わらない）。
"""

import os
from collections.abc import Iterable
from pathlib import Path

from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ports import Fingerprint
from textbook_creator.workflow.runtime.reader import STATE_FILES

RECENT_RUNS = 3
MISSING: Fingerprint = (0, 0)


def mark(path: Path) -> Fingerprint:
    try:
        stat = path.stat()
    except OSError:
        return MISSING
    return (stat.st_mtime_ns, stat.st_size)


def marks(paths: Iterable[Path]) -> Fingerprint:
    return tuple(value for path in paths for value in mark(path))


def files_in(directory: Path) -> list[Path]:
    """フォルダの直下のファイル（名前の順）。フォルダがなければ空。"""
    try:
        entries = sorted(os.scandir(directory), key=lambda entry: entry.name)
    except OSError:
        return []
    return [Path(entry.path) for entry in entries if entry.is_file()]


class BookChangeProbe:
    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

    def fingerprints(self) -> dict[str, Fingerprint]:
        paths = self.paths
        git_dir = paths.root / ".git"
        found: dict[str, Fingerprint] = {
            "book": marks(
                [
                    paths.meta_path,
                    paths.progress_path,
                    paths.outline_path,
                    paths.finish_state_path,
                    paths.finish_report_path,
                ]
            ),
            "loop": marks([paths.control_path, paths.stop_file]),
            # 考えている最中のエージェントの様子（sessions/ の生ログ）も、変わったら知らせる
            "intake": marks(
                files_in(paths.requirements_dir)
                + files_in(paths.requirements_dir / "versions")
                + files_in(paths.requirements_dir / "sessions")
            ),
            "chat": marks(files_in(paths.chat_dir) + files_in(paths.chat_dir / "sessions")),
            "revisions": mark(paths.revision_items_path),
            "ledger": marks([paths.ledger_path, paths.conflicts_path]),
            "versions": marks([git_dir / "HEAD", git_dir / "logs" / "HEAD"]),
            "notifications": mark(paths.runs_dir / "notifications.jsonl"),
        }
        for job_file in files_in(paths.jobs_dir):
            if job_file.suffix == ".json":
                found[f"job/{job_file.stem}"] = mark(job_file)
        for run_dir in self.recent_runs():
            found[f"run/{run_dir.name}"] = marks(run_dir / name for name in STATE_FILES)
            found[f"spans/{run_dir.name}"] = mark(run_dir / "spans.jsonl")
        return found

    def recent_runs(self) -> list[Path]:
        """新しい実行（実行の ID は始めた日時で始まるので、名前の順で新しいものが後ろ）。"""
        try:
            entries = [entry for entry in os.scandir(self.paths.runs_dir) if entry.is_dir()]
        except OSError:
            return []
        entries.sort(key=lambda entry: entry.name)
        return [Path(entry.path) for entry in entries[-RECENT_RUNS:]]
