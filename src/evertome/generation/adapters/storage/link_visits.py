"""見に行ったリンクの記録の読み書き（research/。#168）。

- 元：エージェントのセッションの生ログ（runs/<実行>/sessions/*.jsonl、requirements/sessions/、
  chat/sessions/）。生ログはバージョンの記録に入らないので、ここで要るところだけを抜き出して残す
- 役・章：実行のトレース（runs/<実行>/spans.jsonl）の、そのセッションを動かしたスパンから取る
- research/visits.jsonl：記録（1 行 1 件、呼んだ時刻の順）。バージョンの記録に入る
- research/scanned.json：読んだ生ログと、読んだときの大きさ。大きさが変わったもの（動いている
  実行の生ログ）だけ読み直す。生ログが消えても、その記録は消さない

記録の形と結果の見分け方は domain/link_visits.py。
"""

import json
import os
import re
import uuid
from pathlib import Path
from typing import Any

from evertome.common.file_lock import FileStateLock
from evertome.common.files import read_json, write_json_atomic
from evertome.common.text import shorten
from evertome.generation.adapters.storage.book_files import BookFileStore
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.link_visits import (
    LINK_TOOLS,
    PROMPT_LIMIT,
    LinkTool,
    LinkVisit,
    classify_result,
    fetch_header,
)

RUN_GRAPH = re.compile(r"-([a-z_]+)-[0-9a-f]+$")  # 実行のフォルダ名（日時-グラフ-乱数）からグラフ

TOOL_MARKERS = tuple(f'"{tool}"' for tool in LINK_TOOLS)

# 実行の外のセッション（フォルダ → フェーズと役の名前）
OUTSIDE_RUNS = {"requirements": "要件定義", "chat": "チャット"}


class LinkVisitLog:
    """domain/ports.py の LinkVisitRepository の実装。"""

    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths
        # 画面のサーバーとループが同時に読み直しても、記録を取りこぼさないように囲む
        self.lock = FileStateLock.for_path(paths.research_dir / ".visits.lock")

    def record(self, visit: LinkVisit) -> None:
        with self.lock.hold():
            with self.paths.link_visits_path.open("a", encoding="utf8") as log:
                log.write(visit.model_dump_json() + "\n")

    def visits(self) -> list[LinkVisit]:
        path = self.paths.link_visits_path
        if not path.exists():
            return []
        visits = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                visits.append(LinkVisit.model_validate_json(line))
        return visits

    def refresh(self) -> int:
        with self.lock.hold():
            scanned: dict[str, int] = read_json(self.paths.link_scan_path) or {}
            changed = {}
            for log in BookFileStore(self.paths).session_logs():
                relative = log.relative_to(self.paths.root).as_posix()
                size = log.stat().st_size
                if scanned.get(relative) != size:
                    changed[relative] = (log, size)
            if not changed:
                return 0
            kept = [visit for visit in self.visits() if visit.session not in changed]
            seen = {visit.tool_use_id for visit in kept}
            sessions = SessionPlaces(self.paths)
            added = 0
            for relative, (log, size) in changed.items():
                for visit in read_session(log, relative, sessions.place_of(log)):
                    if visit.tool_use_id in seen:
                        continue
                    seen.add(visit.tool_use_id)
                    kept.append(visit)
                    added += 1
                scanned[relative] = size
            kept.sort(key=lambda visit: (visit.at, visit.tool_use_id))
            write_lines_atomic(
                self.paths.link_visits_path,
                [visit.model_dump_json() for visit in kept],
            )
            write_json_atomic(self.paths.link_scan_path, dict(sorted(scanned.items())))
            return added


class SessionPlaces:
    """生ログ → （フェーズ, 役, 章などの場所）。実行の生ログは、その実行のトレースから引く。"""

    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths
        self.by_run: dict[Path, dict[str, tuple[str, str]]] = {}

    def place_of(self, log: Path) -> tuple[str, str, str]:
        relative = log.relative_to(self.paths.root).parts
        if relative[0] in OUTSIDE_RUNS:
            name = OUTSIDE_RUNS[relative[0]]
            return name, name, ""
        run_dir = log.parent.parent
        match = RUN_GRAPH.search(run_dir.name)
        phase = match.group(1) if match else ""
        role_and_place = self.spans_of(run_dir).get(f"sessions/{log.name}")
        if role_and_place:
            return phase, *role_and_place
        return phase, log.stem.rsplit("-", 1)[0], ""

    def spans_of(self, run_dir: Path) -> dict[str, tuple[str, str]]:
        if run_dir not in self.by_run:
            self.by_run[run_dir] = read_span_sessions(run_dir / "spans.jsonl")
        return self.by_run[run_dir]


def read_span_sessions(spans_path: Path) -> dict[str, tuple[str, str]]:
    """トレースの、セッションを動かしたスパンから「生ログ → （役, 場所）」。"""
    found: dict[str, tuple[str, str]] = {}
    if not spans_path.exists():
        return found
    with spans_path.open(encoding="utf-8", errors="replace") as file:
        for line in file:
            if "graphloop.session_log" not in line:
                continue
            try:
                attributes = json.loads(line).get("attributes") or {}
            except json.JSONDecodeError:
                continue
            session_log = attributes.get("graphloop.session_log")
            if not session_log:
                continue
            role = str(attributes.get("gen_ai.agent.name") or attributes.get("graphloop.node", ""))
            place = str(
                attributes.get("graphloop.context.chapter_id")
                or attributes.get("graphloop.context.current_part")
                or ""
            )
            found[session_log] = (role, place)
    return found


def read_session(log: Path, relative: str, place: tuple[str, str, str]) -> list[LinkVisit]:
    """生ログ 1 つから、WebFetch・WebSearch の呼び出しと、その返事を拾う。

    生ログは大きい（返事にページの中身が入る）。道具の名前を含む行だけを先に読み、呼び出しの
    ID が分かってから、その ID を含む行だけを読む。
    """
    phase, role, where = place
    uses: dict[str, tuple[LinkTool, dict[str, Any], str]] = {}
    with log.open(encoding="utf-8", errors="replace") as file:
        for line in file:
            if not any(marker in line for marker in TOOL_MARKERS):
                continue
            message = parse(line)
            for block in blocks_of(message):
                name = block.get("name")
                if name not in ("WebFetch", "WebSearch") or not block.get("id"):
                    continue
                if isinstance(block.get("input"), dict):
                    uses[block["id"]] = (name, block["input"], str(message.get("received_at", "")))
    if not uses:
        return []
    results: dict[str, tuple[bool, str | None]] = {}
    with log.open(encoding="utf-8", errors="replace") as file:
        for line in file:
            if '"tool_use_id"' not in line or not any(tool_id in line for tool_id in uses):
                continue
            for block in blocks_of(parse(line)):
                tool_id = block.get("tool_use_id")
                if tool_id in uses:
                    results[tool_id] = (bool(block.get("is_error")), text_of(block.get("content")))
    visits = []
    for tool_id, (name, given, at) in uses.items():
        is_error, content = results.get(tool_id, (False, None))
        outcome, detail = classify_result(is_error, content)
        status, characters = fetch_header(content) if name == "WebFetch" else (None, None)
        target = given.get("url", "") if name == "WebFetch" else given.get("query", "")
        visits.append(
            LinkVisit(
                tool=name,
                target=str(target),
                at=at,
                phase=phase,
                role=role,
                place=where,
                outcome=outcome,
                detail=detail,
                prompt=shorten(str(given.get("prompt", "")), PROMPT_LIMIT),
                status=status,
                characters=characters,
                session=relative,
                tool_use_id=tool_id,
            )
        )
    return visits


def parse(line: str) -> dict[str, Any]:
    try:
        message = json.loads(line)
    except json.JSONDecodeError:
        return {}
    return message if isinstance(message, dict) else {}


def blocks_of(message: dict[str, Any]) -> list[dict[str, Any]]:
    content = message.get("content")
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict)]


def text_of(content: Any) -> str | None:
    """道具の返事の中身を文字にする（文字のことも、文字のかたまりの並びのこともある）。"""
    if content is None:
        return None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            str(part.get("text", "")) if isinstance(part, dict) else str(part) for part in content
        )
    return str(content)


def write_lines_atomic(path: Path, lines: list[str]) -> None:
    """1 行 1 件のファイルを、一時ファイルに書いてから置き換える。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    try:
        temporary_path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
        os.replace(temporary_path, path)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise
