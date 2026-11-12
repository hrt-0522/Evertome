"""人への通知。止めずに知らせたいこと（長い待ち、続けて動けない、終わった）に使う。

通知は失敗しても実行を止めない。必ずファイル（runs/notifications.jsonl）にも残すので、
ダッシュボードや後からの確認で見落とさない。

ここにはファイルに残す通知と、通知を束ねる部品だけを置く。macOS の通知センターに出す通知は
外部とのつながりなので adapters/notify/ に置き、entrypoints/bootstrap.py が組み立てて渡す。
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from textbook_creator.common.files import append_json_line, now_iso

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


@dataclass
class CompositeNotifier:
    notifiers: list[Notifier]

    def notify(self, title: str, message: str, run_id: str | None = None) -> None:
        for notifier in self.notifiers:
            try:
                notifier.notify(title, message, run_id)
            except Exception:  # 通知の失敗で実行は止めない
                logger.exception("通知を送れませんでした")
