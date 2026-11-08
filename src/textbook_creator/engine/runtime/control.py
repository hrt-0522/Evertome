"""止める指示：停止ファイル（ノードの切れ目で止める）とシグナル（すぐ止める）。"""

import asyncio
import signal
from pathlib import Path


class StopControl:
    def __init__(self, stop_file: Path | None) -> None:
        self.stop_file = stop_file
        self.signal_received = False

    def stop_requested(self) -> bool:
        if self.signal_received:
            return True
        return self.stop_file is not None and self.stop_file.exists()

    def install_signal_handlers(self, task: asyncio.Task) -> None:
        """Ctrl-C と SIGTERM で、動いているノードを打ち切る。"""
        loop = asyncio.get_running_loop()

        def on_signal() -> None:
            self.signal_received = True
            task.cancel()

        for signal_number in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(signal_number, on_signal)
            except (NotImplementedError, RuntimeError):
                pass  # シグナルを扱えない環境（テストなど）では入れない
