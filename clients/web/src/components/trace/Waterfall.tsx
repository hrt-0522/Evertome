import { ChevronDown, ChevronRight } from "lucide-react";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { i18n } from "../../i18n";
import { formatDuration, secondsBetween } from "../../lib/format";
import { ATTR, type SpanKind, type SpanRow, kindOf, num } from "../../lib/spans";
import type { Verdict } from "../../lib/traceVerdicts";

export const KIND_STYLE: Record<SpanKind, { bar: string; dot: string }> = {
  run: { bar: "bg-slate-400/40", dot: "bg-slate-300" },
  graph: { bar: "bg-slate-400/30", dot: "bg-slate-400" },
  node: { bar: "bg-sky-400/50", dot: "bg-sky-300" },
  agent: { bar: "bg-violet-400/70", dot: "bg-violet-300" },
  chat: { bar: "bg-indigo-300/50", dot: "bg-indigo-300" },
  tool: { bar: "bg-teal-400/60", dot: "bg-teal-300" },
  wait: { bar: "bg-amber-400/40", dot: "bg-amber-300" },
};

/** スパンの種類の名前（今の言語） */
export function kindLabel(kind: SpanKind): string {
  return i18n.t(`span.kind.${kind}`);
}

interface WaterfallProps {
  rows: SpanRow[];
  now: number;
  selectedId: string | null;
  collapsed: Set<string>;
  onToggle: (spanId: string) => void;
  onSelect: (spanId: string) => void;
  /** スパンの名前の横に添える判定（関門と検査役。#349） */
  verdictOf?: (span: SpanRow["span"]) => Verdict | null;
}

/**
 * スパンの滝の図。行は一覧（list）で、スパンの名前はボタン（キーボードでも選べる）。
 * 子のあるスパンは、左の矢印で開け閉めする。
 */
export function Waterfall({ rows, now, selectedId, collapsed, onToggle, onSelect, verdictOf }: WaterfallProps) {
  const { t } = useTranslation();
  const range = useMemo(() => {
    if (rows.length === 0) return { start: now, end: now + 1 };
    let start = Infinity;
    let end = -Infinity;
    for (const { span, running } of rows) {
      start = Math.min(start, Date.parse(span.start_time));
      end = Math.max(end, running || !span.end_time ? now : Date.parse(span.end_time));
    }
    return { start, end: Math.max(end, start + 1000) };
  }, [rows, now]);
  const total = range.end - range.start;

  const ticks = useMemo(() => {
    const count = 6;
    return Array.from({ length: count + 1 }, (_, index) => ({
      left: (index / count) * 100,
      label: formatDuration(((total / count) * index) / 1000),
    }));
  }, [total]);

  return (
    <div className="text-[12px]">
      <div className="text-muted-foreground sticky top-0 z-10 grid grid-cols-[minmax(260px,34%)_1fr_88px] border-b border-white/5 bg-[#0c111b]/95 py-2 text-[10.5px] backdrop-blur">
        <div className="px-3">{t("span.column")}</div>
        <div className="relative h-4">
          {ticks.map((tick) => (
            <span key={tick.left} className="absolute -translate-x-1/2 font-mono" style={{ left: `${tick.left}%` }}>
              {tick.label}
            </span>
          ))}
        </div>
        <div className="pr-3 text-right">{t("span.time")}</div>
      </div>
      <div role="list" aria-label={t("span.list")}>
        {rows.map(({ span, depth, running, hasChildren }) => {
          const kind = kindOf(span);
          const style = KIND_STYLE[kind];
          const startMs = Date.parse(span.start_time);
          const endMs = running || !span.end_time ? now : Date.parse(span.end_time);
          const left = ((startMs - range.start) / total) * 100;
          const width = Math.max(((endMs - startMs) / total) * 100, 0.25);
          const seconds = secondsBetween(span.start_time, running ? null : span.end_time, now);
          const tokens = num(span, ATTR.input) + num(span, ATTR.output);
          const failed = span.status === "error" || span.status === "denied";
          const verdict = verdictOf?.(span) ?? null;
          return (
            <div
              key={span.span_id}
              role="listitem"
              onClick={() => onSelect(span.span_id)}
              className={`grid cursor-pointer grid-cols-[minmax(260px,34%)_1fr_88px] items-center border-b border-white/[0.03] py-1 hover:bg-white/[0.03] ${
                selectedId === span.span_id ? "bg-cyan-400/[0.06]" : ""
              }`}
            >
              <div className="flex min-w-0 items-center gap-1.5 px-3" style={{ paddingLeft: 12 + depth * 14 }}>
                {hasChildren ? (
                  <button
                    type="button"
                    aria-label={collapsed.has(span.span_id) ? t("span.expand") : t("span.collapse")}
                    onClick={(event) => {
                      event.stopPropagation();
                      onToggle(span.span_id);
                    }}
                    className="text-muted-foreground hover:text-slate-200"
                  >
                    {collapsed.has(span.span_id) ? <ChevronRight size={13} /> : <ChevronDown size={13} />}
                  </button>
                ) : (
                  <span className="w-[13px]" />
                )}
                <span className={`h-2 w-2 shrink-0 rounded-full ${style.dot}`} />
                <button
                  type="button"
                  aria-pressed={selectedId === span.span_id}
                  onClick={(event) => {
                    event.stopPropagation();
                    onSelect(span.span_id);
                  }}
                  className={`min-w-0 truncate text-left hover:underline ${failed ? "text-rose-300" : "text-slate-200"}`}
                  title={span.name}
                >
                  {span.name}
                </button>
                {span.attributes[ATTR.outcome] != null && (
                  <span className="shrink-0 rounded bg-white/5 px-1 font-mono text-[10px] text-slate-400">
                    {String(span.attributes[ATTR.outcome])}
                  </span>
                )}
                {verdict && (
                  <span
                    className={`shrink-0 rounded px-1 text-[10.5px] ${
                      verdict.passed ? "bg-lime-400/10 text-lime-300" : "bg-rose-400/10 text-rose-300"
                    }`}
                  >
                    {verdict.text}
                  </span>
                )}
                {tokens > 0 && kind === "agent" && (
                  <span className="text-muted-foreground shrink-0 font-mono text-[10px]">
                    {Math.round(tokens / 1000)}K tok
                  </span>
                )}
              </div>
              <div className="relative h-4">
                <div
                  className={`absolute top-0.5 h-3 rounded-[4px] ${style.bar} ${running ? "running-bar" : ""} ${failed ? "ring-1 ring-rose-400/70" : ""}`}
                  style={{ left: `${left}%`, width: `${width}%` }}
                />
              </div>
              <div className={`pr-3 text-right font-mono text-[11px] ${running ? "text-cyan-300" : "text-slate-400"}`}>
                {formatDuration(seconds)}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
