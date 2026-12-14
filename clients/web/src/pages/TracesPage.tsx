import { traceName } from "../i18n/vocab";
import { Link, useNavigate } from "@tanstack/react-router";
import type { TFunction } from "i18next";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useBooks, useTraces } from "../api/hooks";
import type { TraceItem, TraceQuery } from "../api/models";
import { Button } from "../components/ui/button";
import { DataTable, dataColumns } from "../components/ui/DataTable";
import { Input } from "../components/ui/input";
import { formatDateTime, formatDuration, secondsBetween } from "../lib/format";
import {
  SHELL_LABELS,
  TRACE_RESULTS,
  type TraceResult,
  type TraceSearch,
  bookLink,
  runLink,
  traceLink,
} from "../lib/router";

export const RESULT_STYLE: Record<TraceResult, string> = {
  passed: "bg-success/10 text-success",
  failed: "bg-destructive/10 text-destructive",
  running: "bg-primary/10 text-primary",
  stopped: "bg-muted text-foreground",
  error: "bg-destructive/10 text-destructive",
};

const column = dataColumns<TraceItem>();

/** 列。本を選んでいなければ（全部の本。#380）、いちばん前に本の列を足す */
function traceColumns(acrossBooks: boolean, t: TFunction) {
  const bookColumn = column.accessor("book_name", {
    header: t("traces.columns.book"),
    cell: ({ row: { original: trace } }) => (
      <Link {...bookLink(trace.book_id)} className="text-foreground hover:underline">
        {trace.book_name}
      </Link>
    ),
  });
  return [
    ...(acrossBooks ? [bookColumn] : []),
    column.accessor("label", {
      header: t("traces.columns.attempt"),
      cell: ({ row: { original: trace } }) => (
        <Link {...traceLink(trace.book_id, trace.id)} className="text-foreground font-medium hover:underline">
          {traceName(trace)}
        </Link>
      ),
    }),
    column.accessor("result", {
      header: t("traces.columns.result"),
      cell: ({ row: { original: trace } }) => (
        <span className={`rounded-md px-1.5 py-0.5 text-[11px] ${RESULT_STYLE[trace.result]}`}>
          {t(`traces.result.${trace.result}`)}
        </span>
      ),
    }),
    column.accessor("rounds", {
      header: t("traces.columns.rounds"),
      meta: { align: "right", className: "font-mono tabular-nums text-foreground" },
      cell: ({ getValue }) => getValue() ?? "―",
    }),
    column.accessor("roles", {
      header: t("traces.columns.roles"),
      enableSorting: false,
      meta: { className: "text-[12px] text-muted-foreground" },
      cell: ({ getValue }) => getValue().join(t("traces.roleSeparator")),
    }),
    column.accessor("start_time", {
      header: t("traces.columns.started"),
      meta: { className: "text-[12px] text-muted-foreground tabular-nums" },
      cell: ({ getValue }) => formatDateTime(getValue()),
    }),
    column.display({
      id: "duration",
      header: t("traces.columns.duration"),
      meta: { align: "right", className: "font-mono text-[12px] text-muted-foreground" },
      cell: ({ row: { original: trace } }) => formatDuration(secondsBetween(trace.start_time, trace.end_time)),
    }),
    column.accessor("run_id", {
      header: t("traces.columns.run"),
      meta: { className: "font-mono text-[11.5px]" },
      cell: ({ row: { original: trace } }) => (
        <Link {...runLink(trace.book_id, trace.run_id, "trace")} className="text-muted-foreground hover:underline">
          {trace.run_id}
        </Link>
      ),
    }),
  ];
}

const SELECT_CLASS = "border-input bg-background rounded-md border px-2 py-1.5 text-foreground";

/**
 * トレース（全体の画面。#349、docs/design/ui.md 9 節）。仕事の単位（章の 1 試行・修正項目の 1 試行）を
 * 新しい順に並べ、本・章・役・結果・期間で絞る。絞り込みは URL に残す。本を選ばなければ全部の本（#380）。
 */
export function TracesPage({ search }: { search: TraceSearch }) {
  const { t } = useTranslation();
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
  const columns = useMemo(() => traceColumns(bookId === null, t), [bookId, t]);
  const update = (change: Partial<TraceSearch>) =>
    void navigate({ to: "/traces", search: { ...search, ...change }, replace: true });

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div>
        <h1 className="text-foreground text-xl font-semibold">{SHELL_LABELS.traces}</h1>
        <p className="text-muted-foreground text-[13px]">{t("traces.about")}</p>
      </div>
      <div className="flex flex-wrap items-end gap-3 text-[12.5px]">
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">{t("traces.filter.book")}</span>
          <select
            aria-label={t("traces.filter.book")}
            value={bookId ?? ""}
            onChange={(event) => update({ book: event.target.value || undefined })}
            className={SELECT_CLASS}
          >
            <option value="">{t("traces.filter.allBooks")}</option>
            {(books ?? []).map(({ book }) => (
              <option key={book.id} value={book.id}>
                {book.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">{t("traces.filter.chapter")}</span>
          <Input
            aria-label={t("traces.filter.chapter")}
            value={search.chapter ?? ""}
            onChange={(event) => update({ chapter: event.target.value.trim() || undefined })}
            placeholder={t("traces.filter.chapterExample")}
            className="w-28"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">{t("traces.filter.role")}</span>
          <Input
            aria-label={t("traces.filter.role")}
            value={search.role ?? ""}
            onChange={(event) => update({ role: event.target.value.trim() || undefined })}
            placeholder={t("traces.filter.roleExample")}
            className="w-40"
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">{t("traces.filter.result")}</span>
          <select
            aria-label={t("traces.filter.result")}
            value={search.result ?? ""}
            onChange={(event) => update({ result: (event.target.value || undefined) as TraceResult | undefined })}
            className={SELECT_CLASS}
          >
            <option value="">{t("traces.filter.all")}</option>
            {TRACE_RESULTS.map((result) => (
              <option key={result} value={result}>
                {t(`traces.result.${result}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">{t("traces.filter.since")}</span>
          <Input
            type="date"
            aria-label={t("traces.filter.since")}
            value={search.since ?? ""}
            onChange={(event) => update({ since: event.target.value || undefined })}
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">{t("traces.filter.until")}</span>
          <Input
            type="date"
            aria-label={t("traces.filter.until")}
            value={search.until ?? ""}
            onChange={(event) => update({ until: event.target.value || undefined })}
          />
        </label>
      </div>
      <>
        {error && <p className="text-destructive text-[12px]">{error}</p>}
        {items === null && !error ? (
          <div role="status" className="text-muted-foreground py-6 text-center text-[13px]">
            {t("traces.loading")}
          </div>
        ) : (
          <DataTable
            label={t("traces.table")}
            data={items ?? []}
            columns={columns}
            getRowId={(trace) => trace.id}
            empty={Object.keys(filter).length > 0 ? t("traces.emptyFiltered") : t("traces.empty")}
          />
        )}
        {hasMore && (
          <Button type="button" variant="outline" disabled={loadingMore} onClick={() => void loadMore()}>
            {loadingMore ? t("traces.loadingMore") : t("traces.loadMore")}
          </Button>
        )}
      </>
    </div>
  );
}
