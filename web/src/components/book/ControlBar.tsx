import { graphName, loopMessageText } from "../../i18n/vocab";
import { useTranslation } from "react-i18next";
import { Loader2, Play, RotateCw, Square } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import type { BookSummary } from "../../api/models";
import { StatusBadge } from "../ui/StatusBadge";

const RESUMABLE = ["running", "waiting", "paused", "stopped"];

/** Start と Stop。押すと「動かしたいか」を切り替え、サーバーがループのプロセスを起こす・止める。
 *  Start が始めるのは、本の状態で決まるフェーズ（設計書がなければ計画、あれば実行。
 *  全章を書き終えていて、採用した修正項目があれば修正）。 */
export function ControlBar({ summary, onChange }: { summary: BookSummary; onChange: () => void }) {
  const { t } = useTranslation();
  const [pending, setPending] = useState<"start" | "stop" | "restart" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const status = summary.status;
  if (!status) return null;
  const stopping = status.desired === "stopped" && status.alive;
  const latest = status.latest_run;
  const resumable = latest && status.graph === status.next_graph && RESUMABLE.includes(latest.status);
  const restarting = status.restarting && status.alive;
  // 止めている途中に押すと、止めるのを取り消す（起こし直さない）。表示も動きのとおりにする
  const startLabel = stopping
    ? t("control.cancelStop")
    : t(resumable ? "control.resume" : "control.start", {
        phase: graphName(status.next_graph, status.next_graph_label),
      });
  const outdated = status.alive && status.code_outdated && !stopping && !restarting;

  const act = async (action: "start" | "stop" | "restart") => {
    setPending(action);
    setError(null);
    try {
      if (action === "start") await api.start(summary.book.id);
      else if (action === "restart") await api.restart(summary.book.id);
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
              ? t("control.stopping")
              : restarting
                ? t("control.restarting")
                : t("control.running", { phase: graphName(status.graph, status.graph_label) })
            : t("control.stopped")}
        </span>
        <span className="rounded-md bg-white/5 px-1.5 py-0.5 text-[11px] text-slate-400">
          {t("control.desiredLabel", { value: t(`control.desired.${status.desired}`) })}
        </span>
        {status.latest_run && <StatusBadge status={status.latest_run.status} />}
      </div>
      {status.message && <span className="text-muted-foreground text-[12px]">{loopMessageText(status)}</span>}
      <div className="ml-auto flex items-center gap-2">
        <button
          type="button"
          onClick={() => act("start")}
          disabled={pending !== null || (status.alive && !stopping) || restarting}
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
      {outdated && (
        <div className="flex w-full flex-wrap items-center gap-3 rounded-lg bg-amber-400/10 px-3 py-2 text-[12px] text-amber-200">
          <span>{t("control.outdated")}</span>
          <button
            type="button"
            onClick={() => act("restart")}
            disabled={pending !== null}
            className="ml-auto inline-flex items-center gap-1.5 rounded-md bg-amber-300/90 px-3 py-1 text-[12px] font-semibold text-slate-950 hover:bg-amber-200 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400"
          >
            {pending === "restart" ? <Loader2 size={13} className="animate-spin" /> : <RotateCw size={13} />}
            {t("control.restart")}
          </button>
        </div>
      )}
      {error && <div className="w-full text-[12px] text-rose-300">{error}</div>}
    </div>
  );
}
