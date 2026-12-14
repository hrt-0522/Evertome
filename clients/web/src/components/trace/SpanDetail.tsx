import { FileText, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useState } from "react";
import { api } from "../../api/client";
import type { Span } from "../../api/models";
import { formatClock, formatDuration, secondsBetween } from "../../lib/format";
import { ATTR, kindOf } from "../../lib/spans";
import { KIND_STYLE, kindLabel } from "./Waterfall";

interface SpanDetailProps {
  bookId: string;
  runId: string;
  span: Span;
  running: boolean;
  now: number;
  onClose: () => void;
}

export function SpanDetail({ bookId, runId, span, running, now, onClose }: SpanDetailProps) {
  const { t } = useTranslation();
  const kind = kindOf(span);
  const logPath = span.attributes[ATTR.sessionLog] as string | undefined;
  const logName = logPath?.split("/").pop();
  const [log, setLog] = useState<Record<string, unknown>[] | null>(null);
  const [logError, setLogError] = useState<string | null>(null);

  // 別のスパンを選んだら、前のスパンのログを描画の途中で捨てる
  const [shownSpanId, setShownSpanId] = useState(span.span_id);
  if (shownSpanId !== span.span_id) {
    setShownSpanId(span.span_id);
    setLog(null);
    setLogError(null);
  }

  const loadLog = () => {
    if (!logName) return;
    api
      .sessionLog(bookId, runId, logName, 120)
      .then(setLog)
      .catch((error) => setLogError(String(error)));
  };

  const attributes = Object.entries(span.attributes).sort(([a], [b]) => a.localeCompare(b));

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-start justify-between gap-2 border-b border-white/5 px-4 py-3">
        <div className="min-w-0">
          <div className="text-muted-foreground flex items-center gap-2 text-[11px]">
            <span className={`h-2 w-2 rounded-full ${KIND_STYLE[kind].dot}`} />
            {kindLabel(kind)}
            {running && <span className="text-cyan-300">{t("span.running")}</span>}
          </div>
          <div className="mt-0.5 truncate text-sm font-semibold text-slate-100" title={span.name}>
            {span.name}
          </div>
          <div className="text-muted-foreground mt-0.5 font-mono text-[11px]">
            {formatClock(span.start_time)} → {running ? "…" : formatClock(span.end_time)} ·{" "}
            {formatDuration(secondsBetween(span.start_time, running ? null : span.end_time, now))} ·{" "}
            {span.status ?? "open"}
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label={t("common.close")}
          className="text-muted-foreground hover:text-slate-200"
        >
          <X size={16} />
        </button>
      </div>
      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-4 py-3">
        <section>
          <h3 className="mb-1.5 text-[11px] font-semibold tracking-wide text-slate-400">{t("span.attributes")}</h3>
          <dl className="grid grid-cols-[minmax(0,44%)_1fr] gap-x-3 gap-y-1 font-mono text-[11px]">
            {attributes.map(([key, value]) => (
              <div key={key} className="contents">
                <dt className="text-muted-foreground truncate" title={key}>
                  {key}
                </dt>
                <dd className="break-all text-slate-200">
                  {typeof value === "object" ? JSON.stringify(value) : String(value)}
                </dd>
              </div>
            ))}
          </dl>
        </section>
        {span.events.length > 0 && (
          <section>
            <h3 className="mb-1.5 text-[11px] font-semibold tracking-wide text-slate-400">{t("span.events")}</h3>
            <ul className="space-y-1.5">
              {span.events.map((event, index) => (
                <li key={`${event.name}-${index}`} className="rounded-lg bg-white/[0.03] px-2.5 py-1.5">
                  <div className="flex justify-between font-mono text-[11px]">
                    <span className="text-amber-200">{event.name}</span>
                    <span className="text-muted-foreground">{formatClock(event.time)}</span>
                  </div>
                  <pre className="mt-1 font-mono text-[10.5px] break-all whitespace-pre-wrap text-slate-400">
                    {JSON.stringify(event.attributes, null, 1)}
                  </pre>
                </li>
              ))}
            </ul>
          </section>
        )}
        {logName && (
          <section>
            <div className="mb-1.5 flex items-center justify-between">
              <h3 className="text-[11px] font-semibold tracking-wide text-slate-400">{t("span.sessionLog")}</h3>
              <button
                type="button"
                onClick={loadLog}
                className="inline-flex items-center gap-1 rounded-md bg-white/5 px-2 py-0.5 text-[11px] text-slate-300 hover:bg-white/10"
              >
                <FileText size={12} /> {log ? t("span.reread") : t("span.read")}
              </button>
            </div>
            {logError && <div className="text-[11px] text-rose-300">{logError}</div>}
            {log && (
              <ol className="space-y-1">
                {log.map((entry, index) => (
                  <li key={index} className="rounded bg-black/30 px-2 py-1 font-mono text-[10.5px] text-slate-400">
                    <span className="text-cyan-300">{String(entry.type ?? "")}</span> {summarizeLogEntry(entry)}
                  </li>
                ))}
              </ol>
            )}
          </section>
        )}
      </div>
    </div>
  );
}

function summarizeLogEntry(entry: Record<string, unknown>): string {
  const { type: _type, received_at: _at, ...rest } = entry;
  const content = rest.content;
  if (Array.isArray(content)) {
    const parts = content.map((block: Record<string, unknown>) => {
      if (typeof block.text === "string") return block.text;
      if (block.name) return `🔧 ${String(block.name)} ${JSON.stringify(block.input ?? {})}`;
      if ("tool_use_id" in block) return `↩ ${JSON.stringify(block.content ?? "").slice(0, 160)}`;
      if (typeof block.thinking === "string") return `💭 ${block.thinking}`;
      return JSON.stringify(block);
    });
    return clip(parts.join(" ｜ "));
  }
  if (typeof rest.result === "string") return clip(rest.result);
  if (rest.subtype) return clip(`${String(rest.subtype)} ${JSON.stringify(rest.data ?? "")}`);
  return clip(JSON.stringify(rest));
}

function clip(text: string, limit = 320): string {
  return text.length > limit ? `${text.slice(0, limit)}…` : text;
}
