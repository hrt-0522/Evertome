"""配布の流れを観測に出す（#320）：パイプラインと段のスパン、4 つの指標。

OpenTelemetry の全体の Provider は 1 つのプロセスで 1 度しか置けないので、このファイルで
1 度だけ置き、テストごとに中身を空にし、終わったら止める。
"""

import pytest
from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import Counter, Histogram, MeterProvider
from opentelemetry.sdk.metrics.export import AggregationTemporality, InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from textbook_creator.adapters.storage.library import Library
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.delivery.adapters.release_store import FileReleaseStore, JsonlDeploymentLedger
from textbook_creator.delivery.application import telemetry
from textbook_creator.delivery.application.deployments import Delivery
from textbook_creator.delivery.domain.deployments import NothingToPromoteError
from textbook_creator.delivery.domain.publishing import PublishTarget
from textbook_creator.entrypoints.bootstrap import open_book
from textbook_creator.entrypoints.publishing import publish_book, roll_back_book

from .test_publishing import SETTINGS, IdleLauncher, RecordingPublisher, book_with_site

SPANS = InMemorySpanExporter()
# 読むたびに、前に読んでからの分だけを返す（テストごとに数え直す）
METRICS = InMemoryMetricReader(
    preferred_temporality={
        Counter: AggregationTemporality.DELTA,
        Histogram: AggregationTemporality.DELTA,
    }
)


@pytest.fixture(scope="module", autouse=True)
def providers():
    """全体の Provider を置き、終わったら止める（ほかのテストに記録をためない）。

    ほかのテストが先に置いていれば置けないので、そのときは飛ばす。
    """
    tracer_provider = TracerProvider()
    tracer_provider.add_span_processor(SimpleSpanProcessor(SPANS))
    meter_provider = MeterProvider(metric_readers=[METRICS])
    trace.set_tracer_provider(tracer_provider)
    metrics.set_meter_provider(meter_provider)
    if trace.get_tracer_provider() is not tracer_provider:
        pytest.skip("全体の Provider がもう置かれている")
    yield
    tracer_provider.shutdown()
    meter_provider.shutdown()


@pytest.fixture(autouse=True)
def clean(providers):
    SPANS.clear()
    METRICS.get_metrics_data()  # それまでの値を読み捨てる
    yield


@pytest.fixture
def library(tmp_path) -> Library:
    return Library(tmp_path / "books")


@pytest.fixture
def supervisor(library) -> Supervisor:
    return Supervisor(library, IdleLauncher(), open_book)


@pytest.fixture
def delivery(tmp_path) -> Delivery:
    root = tmp_path / "delivery"
    return Delivery(
        publisher=RecordingPublisher(SETTINGS),
        releases=FileReleaseStore(root),
        deployments=JsonlDeploymentLedger(root),
    )


def read_metrics() -> dict[str, list]:
    """前に読んでからの、名前ごとの点（読むと消える）。"""
    data = METRICS.get_metrics_data()
    points: dict[str, list] = {}
    for resource in data.resource_metrics if data else []:
        for scope in resource.scope_metrics:
            for metric in scope.metrics:
                points.setdefault(metric.name, []).extend(metric.data.data_points)
    return points


def test_a_preview_is_a_pipeline_run_with_its_steps_as_tasks(library, supervisor, delivery):
    book = book_with_site(library)
    result = publish_book(supervisor, delivery, book, PublishTarget.PREVIEW)
    spans = SPANS.get_finished_spans()
    [pipeline] = [span for span in spans if span.name == "RUN publish-book"]
    attributes = pipeline.attributes
    assert attributes[telemetry.PIPELINE_NAME] == "publish-book"
    assert attributes[telemetry.PIPELINE_RESULT] == "success"
    assert attributes[telemetry.ENVIRONMENT] == "staging"
    assert attributes[telemetry.ACTION] == "deploy"
    assert attributes[telemetry.BOOK_ID] == book.id
    assert attributes[telemetry.RELEASE_ID] == result.release_id
    assert attributes[telemetry.BOOK_VERSION] == result.book_version
    assert attributes[telemetry.DEPLOYMENT_STATUS] == "succeeded"
    [record] = delivery.deployments.history()
    assert attributes[telemetry.DEPLOYMENT_ID] == record.id
    assert pipeline.status.status_code is StatusCode.OK

    tasks = [
        span for span in spans if span.parent and span.parent.span_id == pipeline.context.span_id
    ]
    names = {span.name for span in tasks}
    assert {"サイトを作り直す", "リリースを作る", "リリースを置く", "控えに送る"} <= names
    for task in tasks:
        assert task.attributes["cicd.pipeline.task.run.result"] == "success"
    # git の段（push など）は「本を入れ替える」などの段の外で、同じパイプラインの子
    [count] = read_metrics()[telemetry.DEPLOYMENTS]
    assert count.value == 1
    assert count.attributes[telemetry.ENVIRONMENT] == "staging"


def test_promote_measures_the_lead_time(library, supervisor, delivery):
    book = book_with_site(library)
    publish_book(supervisor, delivery, book, PublishTarget.PREVIEW)
    publish_book(supervisor, delivery, book, PublishTarget.PRODUCTION)
    measured = read_metrics()
    [lead] = measured[telemetry.LEAD_TIME]
    assert lead.count == 1 and lead.sum >= 0
    counts = {
        (point.attributes[telemetry.ENVIRONMENT], point.attributes[telemetry.ACTION]): point.value
        for point in measured[telemetry.DEPLOYMENTS]
    }
    assert counts == {("staging", "deploy"): 1, ("production", "promote"): 1}


def test_rolling_back_production_measures_the_time_to_restore(library, supervisor, delivery):
    book = book_with_site(library)
    first = publish_book(supervisor, delivery, book, PublishTarget.PREVIEW)
    publish_book(supervisor, delivery, book, PublishTarget.PRODUCTION)
    draft = book.paths.draft_path("ch01")
    draft.write_text(draft.read_text(encoding="utf-8") + "\n\n直した段落", encoding="utf-8")
    publish_book(supervisor, delivery, book, PublishTarget.PREVIEW)
    publish_book(supervisor, delivery, book, PublishTarget.PRODUCTION)
    SPANS.clear()

    roll_back_book(delivery, book, PublishTarget.PRODUCTION, first.release_id)
    [restore] = read_metrics()[telemetry.TIME_TO_RESTORE]
    assert restore.count == 1
    [pipeline] = [span for span in SPANS.get_finished_spans() if span.name == "RUN publish-book"]
    assert pipeline.attributes[telemetry.ACTION] == "rollback"
    assert pipeline.attributes[telemetry.ENVIRONMENT] == "production"


def test_a_refused_run_is_a_failed_pipeline(library, supervisor, delivery):
    book = book_with_site(library)
    with pytest.raises(NothingToPromoteError):
        publish_book(supervisor, delivery, book, PublishTarget.PRODUCTION)
    [pipeline] = SPANS.get_finished_spans()
    assert pipeline.attributes[telemetry.PIPELINE_RESULT] == "failure"
    assert pipeline.attributes["error.type"] == "NothingToPromoteError"
    assert pipeline.status.status_code is StatusCode.ERROR
    assert telemetry.DEPLOYMENTS not in read_metrics()
