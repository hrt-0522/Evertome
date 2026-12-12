import { ArrowRight, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { RunListItem } from "../api/types";
import { useNow } from "../api/useRunData";
import { StatusBadge } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDateTime, formatDuration, formatTokens, formatUsd, secondsBetween } from "../lib/format";
import { useNavigate } from "@tanstack/react-router";
import { runLink } from "../lib/router";
import { useReloadOn } from "../api/useEvents";

const LIVE = new Set(["running", "waiting"]);

export function RunsPage({ bookId }: { bookId: string }) {
  const navigate = useNavigate();
  const [runs, setRuns] = useState<RunListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const now = useNow();

  const load = useCallback(() => {
    api
      .runs(bookId)
      .then((value) => {
        setRuns(value);
        setError(null);
      })
      .catch((caught) => setError(String(caught)));
  }, [bookId]);

  useEffect(() => {
    load();
  }, [load]);
  useReloadOn({ bookId, types: ["run.updated", "loop.changed"] }, load);

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5 flex items-end justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">実行の一覧</h1>
          <p className="text-[13px] text-slate-500">新しい順。変わると自動で出ます。</p>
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
        <Card bodyClassName="p-0">
          <table className="w-full text-[13px]">
            <thead className="text-[11px] text-slate-500">
              <tr className="border-b border-white/5">
                <th className="px-4 py-2.5 text-left font-medium">状態</th>
                <th className="px-3 text-left font-medium">実行</th>
                <th className="px-3 text-left font-medium">始めた時刻</th>
                <th className="px-3 text-right font-medium">経過</th>
                <th className="px-3 text-right font-medium">セッション</th>
                <th className="px-3 text-right font-medium">トークン</th>
                <th className="px-3 text-right font-medium">額（参考）</th>
                <th className="px-4" />
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => {
                const totals = run.totals;
                const tokens = (totals?.input_tokens ?? 0) + (totals?.output_tokens ?? 0);
                return (
                  <tr
                    key={run.run_id}
                    onClick={() => void navigate(runLink(bookId, run.run_id))}
                    className={`cursor-pointer border-b border-white/[0.03] hover:bg-white/[0.03] ${LIVE.has(run.status) ? "bg-cyan-400/[0.03]" : ""}`}
                  >
                    <td className="px-4 py-3">
                      <StatusBadge status={run.status} />
                    </td>
                    <td className="px-3">
                      <div className="font-medium text-slate-100">{run.graph}</div>
                      <div className="font-mono text-[10.5px] text-slate-500">{run.run_id}</div>
                      {(run.error || run.wait_reason) && (
                        <div className="mt-0.5 max-w-md truncate text-[11px] text-amber-200/80">
                          {run.error ?? run.wait_reason}
                        </div>
                      )}
                    </td>
                    <td className="px-3 text-slate-400">{formatDateTime(run.started_at)}</td>
                    <td className="px-3 text-right font-mono text-slate-300 tabular-nums">
                      {formatDuration(
                        secondsBetween(
                          run.started_at,
                          LIVE.has(run.status) ? null : (run.ended_at ?? run.updated_at),
                          now,
                        ),
                      )}
                    </td>
                    <td className="px-3 text-right font-mono text-slate-300 tabular-nums">{totals?.count ?? 0}</td>
                    <td className="px-3 text-right font-mono text-slate-300 tabular-nums">{formatTokens(tokens)}</td>
                    <td className="px-3 text-right font-mono text-slate-300 tabular-nums">
                      {formatUsd(totals?.cost_usd)}
                    </td>
                    <td className="px-4 text-slate-500">
                      <ArrowRight size={14} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
