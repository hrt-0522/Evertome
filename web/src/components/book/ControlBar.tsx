import { Loader2, Play, Square } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import type { BookSummary } from "../../api/types";
import { StatusBadge } from "../ui/Badge";

const DESIRED_LABEL = { running: "動かす", stopped: "止める", idle: "待機" } as const;
const RESUMABLE = ["running", "waiting", "paused", "stopped"];

/** Start と Stop。押すと「動かしたいか」を切り替え、サーバーがループのプロセスを起こす・止める。
 *  Start が始めるのは、本の状態で決まるフェーズ（設計書がなければ計画、あれば実行）。 */
export function ControlBar({ summary, onChange }: { summary: BookSummary; onChange: () => void }) {
  const [pending, setPending] = useState<"start" | "stop" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const status = summary.status;
  if (!status) return null;
  const stopping = status.desired === "stopped" && status.alive;
  const latest = status.latest_run;
  const resumable = latest && status.graph === status.next_graph && RESUMABLE.includes(latest.status);
  const startLabel = `${status.next_graph_label}を${resumable ? "続ける" : "始める"}`;

  const act = async (action: "start" | "stop") => {
    setPending(action);
    setError(null);
    try {
      if (action === "start") await api.start(summary.book.id);
      else await api.stop(summary.book.id);
      onChange();
    } catch (caught) {
      setError(String(caught));
    } finally {
      setPending(null);
    }
  };

  return (
    <div className="glass flex flex-wrap items-center gap-3 rounded-2xl px-4 py-3">
      <div className="flex items-center gap-2">
        <span
          className={`h-2.5 w-2.5 rounded-full ${
            status.alive ? "blink bg-cyan-300 shadow-[0_0_10px_#22d3ee]" : "bg-slate-600"
          }`}
        />
        <span className="text-[13px] text-slate-200">
          {status.alive
            ? stopping
              ? "止めています（ノードの切れ目で止まります）"
              : `${status.graph_label}のループが動いています`
            : "ループは止まっています"}
        </span>
        <span className="rounded-md bg-white/5 px-1.5 py-0.5 text-[11px] text-slate-400">
          指示：{DESIRED_LABEL[status.desired]}
        </span>
        {status.latest_run && <StatusBadge status={status.latest_run.status} />}
      </div>
      {status.message && <span className="text-[12px] text-slate-500">{status.message}</span>}
      <div className="ml-auto flex items-center gap-2">
        <button
          type="button"
          onClick={() => act("start")}
          disabled={pending !== null || (status.alive && !stopping)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-400/90 px-3.5 py-1.5 text-[13px] font-semibold text-slate-950 hover:bg-cyan-300 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400"
        >
          {pending === "start" ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
          {startLabel}
        </button>
        <button
          type="button"
          onClick={() => act("stop")}
          disabled={pending !== null || !status.alive || stopping}
          className="inline-flex items-center gap-1.5 rounded-lg bg-white/5 px-3.5 py-1.5 text-[13px] font-semibold text-slate-200 ring-1 ring-white/10 hover:bg-white/10 disabled:cursor-not-allowed disabled:text-slate-500"
        >
          {pending === "stop" ? <Loader2 size={14} className="animate-spin" /> : <Square size={13} />}
          Stop
        </button>
      </div>
      {error && <div className="w-full text-[12px] text-rose-300">{error}</div>}
    </div>
  );
}
