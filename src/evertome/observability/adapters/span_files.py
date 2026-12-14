"""実行のフォルダの記録のファイル（spans.jsonl・live.json・sessions/）を読み書きする（#503・#504）。

書く方（SpanFileWriter）はエンジンの口 SpanSink の形で、entrypoints が差し込む（#504）。
置き場は Collector の日付ごとのファイルに移る（docs/design/observability.md の移り方 3）。
読むのは runs/ の中だけ。
"""

import json
import re
from pathlib import Path
from typing import Any

from evertome.common.files import append_json_line, read_json, write_json_atomic
from evertome.observability.domain.ports import InvalidOffsetError, UnknownRecordError

RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SPANS_FILE = "spans.jsonl"
LIVE_FILE = "live.json"


def file_mark(path: Path) -> tuple[int, int]:
    """ファイルが変わったかを見分ける印（更新時刻と大きさ。なければ 0）。"""
    if not path.exists():
        return (0, 0)
    stat = path.stat()
    return (stat.st_mtime_ns, stat.st_size)


class SpanFiles:
    def __init__(self, runs_dir: Path) -> None:
        self.runs_dir = runs_dir.resolve()

    def run_dir(self, run_id: str) -> Path:
        """実行 ID を検査してからフォルダを返す（runs/ の外は読ませない）。"""
        if not RUN_ID_PATTERN.match(run_id):
            raise UnknownRecordError(run_id)
        path = (self.runs_dir / run_id).resolve()
        if path.parent != self.runs_dir or not path.is_dir():
            raise UnknownRecordError(run_id)
        return path

    def finished_spans(self, run_id: str) -> list[dict[str, Any]]:
        return self.span_page(run_id, 0, None)[0]

    def finished_size(self, run_id: str) -> int:
        path = self.run_dir(run_id) / SPANS_FILE
        return path.stat().st_size if path.exists() else 0

    def finished_sizes(self) -> dict[str, int]:
        if not self.runs_dir.exists():
            return {}
        return {
            path.parent.name: path.stat().st_size for path in self.runs_dir.glob(f"*/{SPANS_FILE}")
        }

    def span_page(
        self, run_id: str, offset: int, limit: int | None
    ) -> tuple[list[dict[str, Any]], int, bool]:
        """offset から limit 個までのスパン、次に読む位置、書き終えたスパンがまだ残っているか。

        offset は前に返した位置（行の頭）であること。行の途中なら InvalidOffsetError。
        """
        path = self.run_dir(run_id) / SPANS_FILE
        if not path.exists():
            if offset > 0:
                raise InvalidOffsetError(offset)
            return [], 0, False
        with path.open("rb") as file:
            if offset > 0:
                file.seek(offset - 1)
                if file.read(1) != b"\n":
                    raise InvalidOffsetError(offset)
            file.seek(offset)
            data = file.read()
        complete = data[: data.rfind(b"\n") + 1]  # 書きかけの行は次回に回す
        lines = complete.splitlines(keepends=True)
        has_more = limit is not None and len(lines) > limit
        if has_more:
            lines = lines[:limit]
        records = [json.loads(line) for line in lines if line.strip()]
        return records, offset + sum(len(line) for line in lines), has_more

    def open_spans(self, run_id: str) -> list[dict[str, Any]]:
        live = read_json(self.run_dir(run_id) / LIVE_FILE) or {}
        return list(live.get("open_spans", []))

    def change_mark(self, run_id: str) -> tuple[tuple[int, int], ...]:
        run_dir = self.run_dir(run_id)
        return tuple(file_mark(run_dir / name) for name in (SPANS_FILE, LIVE_FILE))

    def session_log(self, run_id: str, log_name: str, tail: int) -> list[Any]:
        if not re.match(r"^[A-Za-z0-9._-]+\.jsonl$", log_name):
            raise UnknownRecordError(log_name)
        path = self.run_dir(run_id) / "sessions" / log_name
        if not path.exists():
            raise UnknownRecordError(log_name)
        lines = path.read_text(encoding="utf-8").splitlines()[-tail:]
        return [json.loads(line) for line in lines if line.strip()]


class SpanFileWriter:
    """実行（や仕事）のフォルダに記録を書く：終わったスパンは spans.jsonl に追記、開いているものは
    live.json に置き換え。"""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def finished(self, record: dict[str, Any]) -> None:
        append_json_line(self.folder / SPANS_FILE, record)

    def open_spans_changed(self, records: list[dict[str, Any]]) -> None:
        write_json_atomic(self.folder / LIVE_FILE, {"open_spans": records})
