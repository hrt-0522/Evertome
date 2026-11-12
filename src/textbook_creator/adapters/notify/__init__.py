"""通知の実装（macOS の通知センター）と、ふだん使う通知の組み立て。

通知の約束（Notifier）とファイルに残す通知は workflow/runtime/notify.py にある。
"""

import platform
import subprocess
from pathlib import Path

from textbook_creator.workflow.runtime.notify import CompositeNotifier, FileNotifier, Notifier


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


def default_notifier(runs_dir: Path, title: str) -> Notifier:
    notifiers: list[Notifier] = [FileNotifier(runs_dir / "notifications.jsonl")]
    if platform.system() == "Darwin":
        notifiers.append(MacNotifier(title))
    return CompositeNotifier(notifiers)
