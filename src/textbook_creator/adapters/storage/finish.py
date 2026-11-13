"""仕上げの人の確認の状態（finish/state.json）と報告（finish/report.json）。

state の status：
- （ファイルなし）：まだ仕上げていない
- awaiting_human：仕上げのグラフが終わり、人の確認を待っている
- completed：人が完成にした（ここから修正フェーズ。直すループの自動起動もここから）

章を実行に戻すと、state を消し、その章を実行フェーズの「これから」に戻す。
実行が全章を書き終えたら、もう一度仕上げる。
"""

from typing import Any

from textbook_creator.adapters.storage.progress import WriteStore
from textbook_creator.common.files import now_iso, read_json, write_json_atomic
from textbook_creator.domain.layout import BookPaths


def finish_state(paths: BookPaths) -> dict[str, Any]:
    return read_json(paths.finish_state_path) or {}


def finish_completed(paths: BookPaths) -> bool:
    return finish_state(paths).get("status") == "completed"


def mark_awaiting(paths: BookPaths) -> None:
    write_json_atomic(
        paths.finish_state_path, {"status": "awaiting_human", "updated_at": now_iso()}
    )


def complete(paths: BookPaths, note: str = "") -> dict[str, Any]:
    if finish_state(paths).get("status") != "awaiting_human":
        raise ValueError("仕上げの報告がまだない（先に仕上げを動かす）")
    state = {"status": "completed", "completed_at": now_iso(), "note": note.strip()}
    write_json_atomic(paths.finish_state_path, state)
    return state


def reopen_chapters(paths: BookPaths, chapter_ids: list[str], reason: str) -> list[str]:
    """章を実行に戻す。戻した章は次の実行で書き直され、全章がそろったらもう一度仕上げる。"""
    store = WriteStore(paths)
    progress = store.progress()
    if progress is None:
        raise ValueError("実行フェーズの進み具合がない")
    known = {chapter.id for chapter in progress.chapters}
    unknown = [chapter_id for chapter_id in chapter_ids if chapter_id not in known]
    if unknown or not chapter_ids:
        raise ValueError("戻す章がない・知らない章：" + "、".join(unknown))
    if not reason.strip():
        raise ValueError("戻す理由を書いてください（執筆役に渡します）")
    for chapter in progress.chapters:
        if chapter.id in chapter_ids:
            chapter.status = "todo"
            chapter.attempts = 0
            chapter.note = f"仕上げで実行に戻した：{reason.strip()}"
    store.save_progress(progress)
    paths.finish_state_path.unlink(missing_ok=True)
    return chapter_ids


def finish_summary(paths: BookPaths) -> dict[str, Any] | None:
    """画面に出す、仕上げの状態と報告（まだ仕上げていなければ None）。"""
    state = finish_state(paths)
    report = read_json(paths.finish_report_path)
    if not state and report is None:
        return None
    return {"state": state, "report": report}
