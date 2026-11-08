"""人への通知。止めずに知らせたいこと（長い待ち、続けて動けない、終わった）に使う。

通知は失敗しても実行を止めない。必ずファイル（runs/notifications.jsonl）にも残すので、
ダッシュボードや後からの確認で見落とさない。
"""

import logging
import platform
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from textbook_creator.engine.io import append_json_line, now_iso

logger = logging.getLogger(__name__)


class Notifier(Protocol):
    def notify(self, title: str, message: str, run_id: str | None = None) -> None: ...


class FileNotifier:
    def __init__(self, path: Path) -> None:
        self.path = path

    def notify(self, title: str, message: str, run_id: str | None = None) -> None:
        append_json_line(
            self.path,
            {"time": now_iso(), "run_id": run_id, "title": title, "message": message},
        )


class MacNotifier:
    """macOS の通知センターに出す（osascript）。title は通知の見出し（使う側の名前）。"""

    def __init__(self, title: str) -> None:
        self.title = title

    def notify(self, title: str, message: str, run_id: str | None = None) -> None:
        script = (
            f"display notification {applescript_string(message)} "
            f"with title {applescript_string(self.title)} "
            f"subtitle {applescript_string(title)}"
        )
        subprocess.run(["osascript", "-e", script], check=False, timeout=10)


def applescript_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


@dataclass
class CompositeNotifier:
    notifiers: list[Notifier]

    def notify(self, title: str, message: str, run_id: str | None = None) -> None:
        for notifier in self.notifiers:
            try:
                notifier.notify(title, message, run_id)
            except Exception:  # 通知の失敗で実行は止めない
                logger.exception("通知を送れませんでした")


def default_notifier(runs_dir: Path, title: str) -> Notifier:
    notifiers: list[Notifier] = [FileNotifier(runs_dir / "notifications.jsonl")]
    if platform.system() == "Darwin":
        notifiers.append(MacNotifier(title))
    return CompositeNotifier(notifiers)
