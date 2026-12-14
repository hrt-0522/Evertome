import { traceName } from "../i18n/vocab";
import { Link } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { type CSSProperties, useMemo, useState } from "react";
import type { TraceDetail } from "../api/models";
import { SpanDetail } from "../components/trace/SpanDetail";
import { Waterfall } from "../components/trace/Waterfall";
import { EmptyState } from "../components/ui/EmptyState";
import { Panel } from "../components/ui/Panel";
import { type PaneWidthRule, ResizeHandle, usePaneWidth } from "../components/ui/ResizeHandle";
import { formatDateTime, formatDuration, secondsBetween } from "../lib/format";
import { runLink } from "../lib/router";
import { type SpanKind, buildRows, kindOf } from "../lib/spans";
import { verdictFor } from "../lib/traceVerdicts";
import { ChapterRounds } from "./ChapterPage";
import { RESULT_STYLE } from "./TracesPage";

const DETAIL_WIDTH: PaneWidthRule = {
  storageKey: "evertome.trace-unit.detail.width",
  defaultWidth: 420,
  minWidth: 300,
  maxWidth: 1000,
  maxScreenFraction: 0.6,
};

/** はじめから畳んでおくスパン：エージェントの中（モデルの往復と道具）。試行の流れ（周・役・関門）が先に見える */
function initiallyCollapsed(detail: TraceDetail): Set<string> {
  const parents = new Set(detail.spans.map((span) => span.parent_span_id));
  return new Set(
    detail.spans.filter((span) => kindOf(span) === "agent" && parents.has(span.span_id)).map((span) => span.span_id),
  );
}

/**
 * トレース 1 つ（仕事の単位。#349）。左にスパンの木（はじめはエージェントの中を畳む）、関門と検査役の
 * スパンの横にその周の判定。右に、選んだスパンの中身（生ログへ）か、周ごとの判定と指摘。
 */
export function TraceDetailPage({ bookId, detail, now }: { bookId: string; detail: TraceDetail; now: number }) {
  const { t } = useTranslation();
  const { trace } = detail;
  const [collapsed, setCollapsed] = useState<Set<string>>(() => initiallyCollapsed(detail));
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detailWidth, setDetailWidth] = usePaneWidth(DETAIL_WIDTH);
  const hidden = useMemo(() => new Set<SpanKind>(), []);
  const finished = useMemo(() => detail.spans.filter((span) => span.end_time !== null), [detail.spans]);
  const open = useMemo(() => detail.spans.filter((span) => span.end_time === null), [detail.spans]);
  const rows = useMemo(() => buildRows(finished, open, collapsed, hidden), [finished, open, collapsed, hidden]);
  const selected = detail.spans.find((span) => span.span_id === selectedId) ?? null;
  const toggle = (spanId: string) =>
    setCollapsed((previous) => {
      const next = new Set(previous);
      if (next.has(spanId)) next.delete(spanId);
      else next.add(spanId);
      return next;
    });

  return (
    <div className="space-y-4">
      <header className="space-y-1.5">
        <div className="text-muted-foreground flex flex-wrap items-center gap-2 text-[12px]">
          <span className={`rounded-md px-1.5 py-0.5 text-[11px] ${RESULT_STYLE[trace.result]}`}>
            {t(`traces.result.${trace.result}`)}
          </span>
          {trace.rounds !== null && <span>{t("traces.detail.rounds", { count: trace.rounds })}</span>}
          <span>{t("traces.detail.from", { time: formatDateTime(trace.start_time) })}</span>
          <span>{formatDuration(secondsBetween(trace.start_time, trace.end_time, now))}</span>
          <span>{t("traces.detail.spans", { count: trace.span_count })}</span>
        </div>
        <h1 className="text-foreground text-xl font-semibold">{traceName(trace)}</h1>
        <p className="text-muted-foreground text-[12px]">
          {t("traces.detail.run")} <span className="font-mono">{trace.run_id}</span> · {t("traces.detail.traceId")}{" "}
          <span className="font-mono">{trace.trace_id}</span>
          {t("traces.detail.traceIdHint")}
        </p>
      </header>
      <div
        style={{ "--detail-width": `${detailWidth}px` } as CSSProperties}
        className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_min(var(--detail-width),60%)]"
      >
        <Panel
          title={t("traces.detail.spanPanel", { count: rows.length })}
          bodyClassName="max-h-[calc(100vh-240px)] overflow-y-auto"
        >
          <Waterfall
            rows={rows}
            now={now}
            selectedId={selectedId}
            collapsed={collapsed}
            onToggle={toggle}
            onSelect={setSelectedId}
            verdictOf={(span) => verdictFor(span, detail.rounds)}
          />
        </Panel>
        <div className="relative min-w-0 space-y-4">
          <ResizeHandle
            rule={DETAIL_WIDTH}
            width={detailWidth}
            onResize={setDetailWidth}
            side="left"
            label={t("traces.detail.resizeDetail")}
            inGap
            className="hidden xl:block"
          />
          {selected && (
            <Panel className="h-[60vh] overflow-hidden" bodyClassName="h-full">
              <div className="flex h-full flex-col">
                <div className="border-border border-b px-3 py-2 text-[12px]">
                  <Link {...runLink(bookId, trace.run_id, "trace")} className="text-primary hover:underline">
                    {t("traces.detail.openRunTrace")}
                  </Link>
                </div>
                <div className="min-h-0 flex-1">
                  <SpanDetail
                    bookId={bookId}
                    runId={trace.run_id}
                    span={selected}
                    running={selected.end_time === null}
                    now={now}
                    onClose={() => setSelectedId(null)}
                  />
                </div>
              </div>
            </Panel>
          )}
          <section aria-label={t("traces.detail.verdicts")} className="space-y-2">
            <h2 className="text-foreground text-[14px] font-semibold">{t("traces.detail.verdicts")}</h2>
            {trace.unit === "chapter" ? (
              <ChapterRounds rounds={detail.rounds} />
            ) : (
              <EmptyState title={t("traces.detail.verdictsElsewhere")} />
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
