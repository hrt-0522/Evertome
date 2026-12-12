import { Link, useNavigate } from "@tanstack/react-router";
import { useMemo } from "react";
import { useBooks, useTraces } from "../api/hooks";
import type { TraceItem, TraceQuery } from "../api/models";
import { Button } from "../components/ui/button";
import { DataTable, dataColumns } from "../components/ui/DataTable";
import { Input } from "../components/ui/input";
import { formatDateTime, formatDuration, secondsBetween } from "../lib/format";
import { SHELL_LABELS, type TraceResult, type TraceSearch, bookLink, runLink, traceLink } from "../lib/router";

export const RESULT_LABELS: Record<TraceResult, string> = {
  passed: "合格",
  failed: "不合格",
  running: "動いている",
  stopped: "止めた",
  error: "失敗",
};

export const RESULT_STYLE: Record<TraceResult, string> = {
  passed: "bg-lime-400/10 text-lime-300",
  failed: "bg-rose-400/10 text-rose-300",
  running: "bg-cyan-400/10 text-cyan-300",
  stopped: "bg-white/5 text-slate-300",
  error: "bg-rose-400/10 text-rose-300",
};

const column = dataColumns<TraceItem>();

/** 列。本を選んでいなければ（全部の本。#380）、いちばん前に本の列を足す */
function traceColumns(acrossBooks: boolean) {
  const bookColumn = column.accessor("book_name", {
    header: "本",
    cell: ({ row: { original: trace } }) => (
      <Link {...bookLink(trace.book_id)} className="text-slate-300 hover:underline">
        {trace.book_name}
      </Link>
    ),
  });
  return [
    ...(acrossBooks ? [bookColumn] : []),
    column.accessor("label", {
      header: "試行",
      cell: ({ row: { original: trace } }) => (
        <Link {...traceLink(trace.book_id, trace.id)} className="font-medium text-slate-100 hover:underline">
          {trace.label}
        </Link>
      ),
    }),
    column.accessor("result", {
      header: "結果",
      cell: ({ row: { original: trace } }) => (
        <span className={`rounded-md px-1.5 py-0.5 text-[11px] ${RESULT_STYLE[trace.result]}`}>
          {RESULT_LABELS[trace.result]}
        </span>
      ),
    }),
    column.accessor("rounds", {
      header: "周",
      meta: { align: "right", className: "font-mono tabular-nums text-slate-300" },
      cell: ({ getValue }) => getValue() ?? "―",
    }),
    column.accessor("roles", {
      header: "役",
      enableSorting: false,
      meta: { className: "text-[12px] text-slate-400" },
      cell: ({ getValue }) => getValue().join("・"),
    }),
    column.accessor("start_time", {
      header: "始めた",
      meta: { className: "text-[12px] text-slate-400 tabular-nums" },
      cell: ({ getValue }) => formatDateTime(getValue()),
    }),
    column.display({
      id: "duration",
      header: "かかった時間",
      meta: { align: "right", className: "font-mono text-[12px] text-slate-400" },
      cell: ({ row: { original: trace } }) => formatDuration(secondsBetween(trace.start_time, trace.end_time)),
    }),
    column.accessor("run_id", {
      header: "実行",
      meta: { className: "font-mono text-[11.5px]" },
      cell: ({ row: { original: trace } }) => (
        <Link {...runLink(trace.book_id, trace.run_id, "trace")} className="text-slate-400 hover:underline">
          {trace.run_id}
        </Link>
      ),
    }),
  ];
}

const SELECT_CLASS = "border-input bg-background rounded-md border px-2 py-1.5 text-slate-100";

/**
 * トレース（全体の画面。#349、docs/design/ui.md 9 節）。仕事の単位（章の 1 試行・修正項目の 1 試行）を
 * 新しい順に並べ、本・章・役・結果・期間で絞る。絞り込みは URL に残す。本を選ばなければ全部の本（#380）。
 */
export function TracesPage({ search }: { search: TraceSearch }) {
  const navigate = useNavigate();
  const { data: books } = useBooks();
  const bookId = search.book ?? null;
  const filter = useMemo<TraceQuery>(
    () => ({
      ...(search.chapter ? { chapter_id: search.chapter } : {}),
      ...(search.role ? { role: search.role } : {}),
      ...(search.result ? { result: search.result } : {}),
      ...(search.since ? { since: search.since } : {}),
      ...(search.until ? { until: search.until } : {}),
    }),
    [search],
  );
  const { items, error, hasMore, loadingMore, loadMore } = useTraces(bookId, filter);
  const columns = useMemo(() => traceColumns(bookId === null), [bookId]);
  const update = (change: Partial<TraceSearch>) =>
    void navigate({ to: "/traces", search: { ...search, ...change }, replace: true });

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">{SHELL_LABELS.traces}</h1>
        <p className="text-muted-foreground text-[13px]">
          仕事の単位（章の 1 試行・修正項目の 1
          試行）ごとのトレースです。新しく始めた順。本を選ばなければ、全部の本を並べます。試行を開くと、スパンの木と、周ごとの関門の判定が並びます。
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-3 text-[12.5px]">
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">本</span>
          <select
            aria-label="本"
            value={bookId ?? ""}
            onChange={(event) => update({ book: event.target.value || undefined })}
            className={SELECT_CLASS}
          >
            <option value="">すべての本</option>
            {(books ?? []).map(({ book }) => (
              <option key={book.id} value={book.id}>
                {book.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">章</span>
          <Input
            aria-label="章"
            value={search.chapter ?? ""}
            onChange={(event) => update({ chapter: event.target.value.trim() || undefined })}
            placeholder="例：ch05"
            className="w-28"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">役</span>
          <Input
            aria-label="役"
            value={search.role ?? ""}
            onChange={(event) => update({ role: event.target.value.trim() || undefined })}
            placeholder="例：writer"
            className="w-40"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">結果</span>
          <select
            aria-label="結果"
            value={search.result ?? ""}
            onChange={(event) => update({ result: (event.target.value || undefined) as TraceResult | undefined })}
            className={SELECT_CLASS}
          >
            <option value="">すべて</option>
            {(Object.keys(RESULT_LABELS) as TraceResult[]).map((result) => (
              <option key={result} value={result}>
                {RESULT_LABELS[result]}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">この日から</span>
          <Input
            type="date"
            aria-label="この日から"
            value={search.since ?? ""}
            onChange={(event) => update({ since: event.target.value || undefined })}
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">この日まで</span>
          <Input
            type="date"
            aria-label="この日まで"
            value={search.until ?? ""}
            onChange={(event) => update({ until: event.target.value || undefined })}
          />
        </label>
      </div>
      <>
        {error && <p className="text-[12px] text-rose-400">{error}</p>}
        {items === null && !error ? (
          <div role="status" className="text-muted-foreground py-6 text-center text-[13px]">
            トレースを読み込んでいます…
          </div>
        ) : (
          <DataTable
            label="トレースの一覧"
            data={items ?? []}
            columns={columns}
            getRowId={(trace) => trace.id}
            empty={
              Object.keys(filter).length > 0
                ? "当てはまる試行はありません。絞り込みを変えてください。"
                : "まだ試行がありません。実行が章を書き始めると、ここに並びます。"
            }
          />
        )}
        {hasMore && (
          <Button type="button" variant="outline" disabled={loadingMore} onClick={() => void loadMore()}>
            {loadingMore ? "読んでいます…" : "もっと読む"}
          </Button>
        )}
      </>
    </div>
  );
}
