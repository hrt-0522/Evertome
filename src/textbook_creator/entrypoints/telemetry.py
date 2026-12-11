"""OpenTelemetry の SDK と送り先を組み立てる（#334。docs/design/observability.md の移り方 2）。

内側（エンジン・生成・配布）は OpenTelemetry の API だけを使い、ここで組み立てた全体の
TracerProvider と MeterProvider に記録が流れる。送り先は OpenTelemetry の標準の環境変数で決める：

- OTEL_EXPORTER_OTLP_ENDPOINT（または OTEL_EXPORTER_OTLP_TRACES_ENDPOINT）：OTLP（HTTP）の送り先。
  例：http://127.0.0.1:4318（手元の Collector や Phoenix）
- OTEL_SDK_DISABLED=true：送らない

送り先がなければ何も組み立てない（API は何もしないまま。spans.jsonl だけを書く）。
"""

import atexit
import logging
import os
from collections.abc import Mapping
from importlib.metadata import PackageNotFoundError, version

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import MetricExporter, PeriodicExportingMetricReader
from opentelemetry.sdk.resources import SERVICE_NAME, SERVICE_VERSION, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter

logger = logging.getLogger(__name__)

PACKAGE_NAME = "textbook-creator"
SERVICE = "textbook-creator"
ENDPOINT_VARIABLES = ("OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
# このプロセスが何か（画面のサーバー・ループ）。OpenTelemetry の service.instance の代わりに付ける
PROCESS_ROLE = "textbook.process.role"


def tool_version() -> str:
    """動いている道具のバージョン（約束 1 の service.version）。"""
    try:
        return version(PACKAGE_NAME)
    except PackageNotFoundError:
        return "unknown"


def wants_export(environment: Mapping[str, str] | None = None) -> bool:
    """送り先が決まっていて、止められていないか。"""
    if environment is None:
        environment = os.environ
    if environment.get("OTEL_SDK_DISABLED", "").strip().lower() == "true":
        return False
    return any(environment.get(name, "").strip() for name in ENDPOINT_VARIABLES)


def make_resource(role: str) -> Resource:
    """道具の名前とバージョン、このプロセスの役。"""
    return Resource.create(
        {SERVICE_NAME: SERVICE, SERVICE_VERSION: tool_version(), PROCESS_ROLE: role}
    )


def make_provider(role: str, exporter: SpanExporter) -> TracerProvider:
    """トレースの TracerProvider。送るのはまとめて（裏の糸で）。"""
    provider = TracerProvider(resource=make_resource(role))
    provider.add_span_processor(BatchSpanProcessor(exporter))
    return provider


def make_meter_provider(role: str, exporter: MetricExporter) -> MeterProvider:
    """メトリクスの MeterProvider。OTEL_METRIC_EXPORT_INTERVAL（既定 60 秒）ごとに送る。"""
    return MeterProvider(
        resource=make_resource(role), metric_readers=[PeriodicExportingMetricReader(exporter)]
    )


def configure_telemetry(role: str) -> TracerProvider | None:
    """送り先が決まっていれば SDK を組み立てて全体に置き、終わるときに残りを送る。"""
    if not wants_export():
        return None
    provider = make_provider(role, OTLPSpanExporter())
    meter_provider = make_meter_provider(role, OTLPMetricExporter())
    trace.set_tracer_provider(provider)
    metrics.set_meter_provider(meter_provider)
    atexit.register(provider.shutdown)
    atexit.register(meter_provider.shutdown)
    logger.info("観測：トレースとメトリクスを OTLP で送ります（%s）", role)
    return provider
