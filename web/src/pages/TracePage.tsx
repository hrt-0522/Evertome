import { useTranslation } from "react-i18next";
import { type CSSProperties, useMemo, useState } from "react";
import type { RunData } from "../api/useRunData";
import { SpanDetail } from "../components/trace/SpanDetail";
import { KIND_STYLE, Waterfall, kindLabel } from "../components/trace/Waterfall";
import { Panel } from "../components/ui/Panel";
import { EmptyState } from "../components/ui/EmptyState";
import { type PaneWidthRule, ResizeHandle, usePaneWidth } from "../components/ui/ResizeHandle";
import { type SpanKind, buildRows } from "../lib/spans";

const KINDS: SpanKind[] = ["run", "graph", "node", "agent", "chat", "tool", "wait"];

const DETAIL_WIDTH: PaneWidthRule = {
  storageKey: "textbook-creator.trace.detail.width",
  defaultWidth: 400,
  minWidth: 300,
  maxWidth: 1000,
  maxScreenFraction: 0.6,
};

export function TracePage({ bookId, runId, data, now }: { bookId: string; runId: string; data: RunData; now: number }) {
  const { t } = useTranslation();
  const [hidden, setHidden] = useState<Set<SpanKind>>(() => new Set<SpanKind>(["chat"]));
  const [collapsed, setCollapsed] = useState<Set<string>>(() => new Set());
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [detailWidth, setDetailWidth] = usePaneWidth(DETAIL_WIDTH);
  const open = useMemo(() => data.detail?.live?.open_spans ?? [], [data.detail?.live?.open_spans]);

  const rows = useMemo(() => {
    const all = buildRows(data.spans, open, collapsed, hidden);
    if (!query) return all;
    const needle = query.toLowerCase();
    return all.filter(
      ({ span }) =>
        span.name.toLowerCase().includes(needle) || JSON.stringify(span.attributes).toLowerCase().includes(needle),
    );
  }, [data.spans, open, collapsed, hidden, query]);

  const selected = useMemo(() => {
    if (!selectedId) return null;
    const finished = data.spans.find((span) => span.span_id === selectedId);
    if (finished) return { span: finished, running: false };
    const running = open.find((span) => span.span_id === selectedId);
    return running ? { span: running, running: true } : null;
  }, [selectedId, data.spans, open]);

  const toggle = <T,>(set: Set<T>, value: T) => {
    const next = new Set(set);
    if (next.has(value)) next.delete(value);
    else next.add(value);
    return next;
  };

  return (
    <div
      style={{ "--detail-width": `${detailWidth}px` } as CSSProperties}
      className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_min(var(--detail-width),60%)]"
    >
      <Panel
        title={t("trace.title", { count: rows.length })}
        actions={
          <div className="flex flex-wrap items-center gap-1.5">
            {KINDS.map((kind) => (
              <button
                key={kind}
                type="button"
                onClick={() => setHidden((previous) => toggle(previous, kind))}
                aria-pressed={!hidden.has(kind)}
                className={`flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] ring-1 ${
                  hidden.has(kind) ? "text-muted-foreground ring-white/5" : "bg-white/5 text-slate-200 ring-white/10"
                }`}
              >
                <span className={`h-1.5 w-1.5 rounded-full ${KIND_STYLE[kind].dot}`} />
                {kindLabel(kind)}
              </button>
            ))}
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={t("trace.filter")}
              className="ml-1 w-44 rounded-md bg-white/5 px-2 py-0.5 text-[11px] text-slate-200 ring-1 ring-white/10 placeholder:text-slate-600"
            />
          </div>
        }
        bodyClassName="max-h-[calc(100vh-190px)] overflow-y-auto"
      >
        {rows.length === 0 ? (
          <div className="p-4">
            <EmptyState title={t("trace.noSpans")} />
          </div>
        ) : (
          <Waterfall
            rows={rows}
            now={now}
            selectedId={selectedId}
            collapsed={collapsed}
            onToggle={(spanId) => setCollapsed((previous) => toggle(previous, spanId))}
            onSelect={setSelectedId}
          />
        )}
      </Panel>
      <div className="relative min-w-0">
        <ResizeHandle
          rule={DETAIL_WIDTH}
          width={detailWidth}
          onResize={setDetailWidth}
          side="left"
          label={t("trace.resizeDetail")}
          inGap
          className="hidden xl:block"
        />
        <Panel className="sticky top-5 h-[calc(100vh-120px)] overflow-hidden" bodyClassName="h-full">
          {selected ? (
            <SpanDetail
              bookId={bookId}
              runId={runId}
              span={selected.span}
              running={selected.running}
              now={now}
              onClose={() => setSelectedId(null)}
            />
          ) : (
            <div className="p-4">
              <EmptyState title={t("trace.choose")}>{t("trace.chooseHint")}</EmptyState>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
