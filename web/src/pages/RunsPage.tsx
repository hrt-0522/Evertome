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
const NUMBER = { align: "right", className: "font-mono text-slate-300 tabular-nums" } as const;

/** 実行の一覧の列（#371）。実行の名前がリンクなので、キーボードでも開ける */
function runColumns(bookId: string, now: number) {
  return [
    column.accessor("status", {
      header: "状態",
      cell: (info) => <StatusBadge status={info.getValue()} />,
    }),
    column.accessor("graph", {
      header: "実行",
      cell: ({ row: { original: run } }) => (
        <div>
          <Link {...runLink(bookId, run.run_id)} className="font-medium text-slate-100 hover:underline">
            {run.graph}
          </Link>
          <div className="text-muted-foreground font-mono text-[10.5px]">{run.run_id}</div>
          {(run.error || run.wait_reason) && (
            <div className="mt-0.5 max-w-md truncate text-[11px] text-amber-200/80">{run.error ?? run.wait_reason}</div>
          )}
        </div>
      ),
    }),
    column.accessor("started_at", {
      header: "始めた時刻",
      sortFn: "datetime",
      cell: (info) => <span className="text-slate-400">{formatDateTime(info.getValue())}</span>,
    }),
    column.accessor(
      (run) => secondsBetween(run.started_at, LIVE.has(run.status) ? null : (run.ended_at ?? run.updated_at), now),
      { id: "elapsed", header: "経過", meta: NUMBER, cell: (info) => formatDuration(info.getValue()) },
    ),
    column.accessor((run) => run.totals?.count ?? 0, { id: "sessions", header: "セッション", meta: NUMBER }),
    column.accessor(tokensOf, {
      id: "tokens",
      header: "トークン",
      meta: NUMBER,
      cell: (info) => formatTokens(info.getValue()),
    }),
    column.accessor((run) => run.totals?.cost_usd ?? 0, {
      id: "cost",
      header: "額（参考）",
      meta: NUMBER,
      cell: ({ row }) => formatUsd(row.original.totals?.cost_usd),
    }),
  ];
}

export function RunsPage({ bookId }: { bookId: string }) {
  const { data: runs, error, reload: load } = useRuns(bookId);
  const now = useNow();
  const columns = useMemo(() => runColumns(bookId, now), [bookId, now]);

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5 flex items-end justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">{SECTION_LABELS.runs}</h1>
          <p className="text-muted-foreground text-[13px]">新しい順。変わると自動で出ます。</p>
        </div>
        <button
          type="button"
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded-lg bg-white/5 px-3 py-1.5 text-[12px] text-slate-300 hover:bg-white/10"
        >
          <RefreshCw size={13} /> 読み直す
        </button>
      </div>
      {error && <div className="mb-4 rounded-lg bg-rose-500/10 px-3 py-2 text-[12px] text-rose-200">{error}</div>}
      {runs && runs.length === 0 && (
        <EmptyState title="まだ実行がありません">
          「状態と操作」の Start か、要件定義の「作る」で始まります。
        </EmptyState>
      )}
      {runs && runs.length > 0 && (
        <Panel bodyClassName="p-0">
          <DataTable
            label="実行の一覧"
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
