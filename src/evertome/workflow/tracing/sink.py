"""エンジンが記録を渡す口（#504。ADR 0091）。

エンジンは記録を作るだけで、どこに置くかは知らない。置き場（今は実行のフォルダの spans.jsonl と
live.json。いずれ Collector）は観測の基盤が持ち、entrypoints がプロセスの始めに組み立てて渡す
（OpenTelemetry の API と SDK の分け方と同じ）。組み立てずに記録を作ろうとすると、黙って記録を
なくさないよう止める。
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol


class SpanSink(Protocol):
    def finished(self, record: dict[str, Any]) -> None:
        """終わったスパン 1 つ（約束 2 の SpanRecord の形）。"""
        ...

    def open_spans_changed(self, records: list[dict[str, Any]]) -> None:
        """今開いているスパンすべて（開いた・変わった・閉じたたびに）。"""
        ...


# 実行（や仕事）のフォルダごとに、記録を渡す先を作る
SpanSinkFactory = Callable[[Path], SpanSink]

_factory: SpanSinkFactory | None = None


def configure_span_sink(factory: SpanSinkFactory) -> None:
    global _factory
    _factory = factory


def span_sink_for(folder: Path) -> SpanSink:
    if _factory is None:
        raise RuntimeError(
            "記録の置き場が組み立てられていません（entrypoints の configure_span_files を呼ぶ）"
        )
    return _factory(folder)
