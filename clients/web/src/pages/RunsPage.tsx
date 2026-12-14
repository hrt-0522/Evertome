import { waitReasonText } from "../i18n/vocab";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { RefreshCw } from "lucide-react";
import { useRuns } from "../api/hooks";
import { useNow } from "../api/useRunData";
import { StatusBadge } from "../components/ui/StatusBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDateTime, formatDuration, formatTokens, formatUsd, secondsBetween } from "../lib/format";
import { Link } from "@tanstack/react-router";
import { useMemo } from "react";
import type { RunListItem } from "../api/models";
import { DataTable, dataColumns } from "../components/ui/DataTable";
import { SECTION_LABELS, runLink } from "../lib/router";

const LIVE = new Set(["running", "waiting"]);

const column = dataColumns<RunListItem>();
const tokensOf = (run: RunListItem) => (run.totals?.input_tokens ?? 0) + (run.totals?.output_tokens ?? 0);
const NUMBER = { align: "right", className: "font-mono text-foreground tabular-nums" } as const;

/** 実行の一覧の列（#371）。実行の名前がリンクなので、キーボードでも開ける */
function runColumns(bookId: string, now: number, t: TFunction) {
  return [
    column.accessor("status", {
      header: t("runs.column.status"),
      cell: (info) => <StatusBadge status={info.getValue()} />,
    }),
    column.accessor("graph", {
      header: t("runs.column.run"),
      cell: ({ row: { original: run } }) => (
        <div>
          <Link {...runLink(bookId, run.run_id)} className="text-foreground font-medium hover:underline">
            {run.graph}
          </Link>
          <div className="text-muted-foreground font-mono text-[10.5px]">{run.run_id}</div>
          {(run.error || run.wait_reason) && (
            <div className="text-warning/80 mt-0.5 max-w-md truncate text-[11px]">
              {run.error ?? waitReasonText(run.wait_reason, run.wait_code, run.wait_values)}
            </div>
          )}
        </div>
      ),
    }),
    column.accessor("started_at", {
      header: t("runs.column.started"),
      sortFn: "datetime",
      cell: (info) => <span className="text-muted-foreground">{formatDateTime(info.getValue())}</span>,
    }),
    column.accessor(
      (run) => secondsBetween(run.started_at, LIVE.has(run.status) ? null : (run.ended_at ?? run.updated_at), now),
      {
        id: "elapsed",
        header: t("runs.column.elapsed"),
        meta: NUMBER,
        cell: (info) => formatDuration(info.getValue()),
      },
    ),
    column.accessor((run) => run.totals?.count ?? 0, {
      id: "sessions",
      header: t("runs.column.sessions"),
      meta: NUMBER,
    }),
    column.accessor(tokensOf, {
      id: "tokens",
      header: t("runs.column.tokens"),
      meta: NUMBER,
      cell: (info) => formatTokens(info.getValue()),
    }),
    column.accessor((run) => run.totals?.cost_usd ?? 0, {
      id: "cost",
      header: t("runs.column.cost"),
      meta: NUMBER,
      cell: ({ row }) => formatUsd(row.original.totals?.cost_usd),
    }),
  ];
}

export function RunsPage({ bookId }: { bookId: string }) {
  const { t } = useTranslation();
  const { data: runs, error, reload: load } = useRuns(bookId);
  const now = useNow();
  const columns = useMemo(() => runColumns(bookId, now, t), [bookId, now, t]);

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5 flex items-end justify-between">
        <div>
          <h1 className="text-foreground text-xl font-semibold">{SECTION_LABELS.runs}</h1>
          <p className="text-muted-foreground text-[13px]">{t("runs.about")}</p>
        </div>
        <button
          type="button"
          onClick={load}
          className="bg-muted text-foreground hover:bg-accent inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[12px]"
        >
          <RefreshCw size={13} /> {t("runs.reload")}
        </button>
      </div>
      {error && <div className="bg-destructive/10 text-destructive mb-4 rounded-lg px-3 py-2 text-[12px]">{error}</div>}
      {runs && runs.length === 0 && <EmptyState title={t("runs.empty")}>{t("runs.emptyHint")}</EmptyState>}
      {runs && runs.length > 0 && (
        <Panel bodyClassName="p-0">
          <DataTable
            label={t("runs.list")}
            data={runs}
            columns={columns}
            getRowId={(run) => run.run_id}
            initialSorting={[{ id: "started_at", desc: true }]}
            rowClassName={(run) => (LIVE.has(run.status) ? "bg-primary/[0.03]" : "")}
          />
        </Panel>
      )}
    </div>
  );
}
