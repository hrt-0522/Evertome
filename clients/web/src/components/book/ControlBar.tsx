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
            status.alive ? "blink bg-primary shadow-[0_0_10px_var(--primary)]" : "bg-secondary"
          }`}
        />
        <span className="text-foreground text-[13px]">
          {status.alive
            ? stopping
              ? t("control.stopping")
              : restarting
                ? t("control.restarting")
                : t("control.running", { phase: graphName(status.graph, status.graph_label) })
            : t("control.stopped")}
        </span>
        <span className="bg-muted text-muted-foreground rounded-md px-1.5 py-0.5 text-[11px]">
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
          className="bg-primary/90 text-primary-foreground hover:bg-primary disabled:bg-secondary disabled:text-muted-foreground inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-[13px] font-semibold disabled:cursor-not-allowed"
        >
          {pending === "start" ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
          {startLabel}
        </button>
        <button
          type="button"
          onClick={() => act("stop")}
          disabled={pending !== null || !status.alive || stopping}
          className="bg-muted text-foreground ring-border hover:bg-accent disabled:text-muted-foreground inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-[13px] font-semibold ring-1 disabled:cursor-not-allowed"
        >
          {pending === "stop" ? <Loader2 size={14} className="animate-spin" /> : <Square size={13} />}
          Stop
        </button>
      </div>
      {outdated && (
        <div className="bg-warning/10 text-warning flex w-full flex-wrap items-center gap-3 rounded-lg px-3 py-2 text-[12px]">
          <span>{t("control.outdated")}</span>
          <button
            type="button"
            onClick={() => act("restart")}
            disabled={pending !== null}
            className="bg-warning/90 text-primary-foreground hover:bg-warning disabled:bg-secondary disabled:text-muted-foreground ml-auto inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-[12px] font-semibold disabled:cursor-not-allowed"
          >
            {pending === "restart" ? <Loader2 size={13} className="animate-spin" /> : <RotateCw size={13} />}
            {t("control.restart")}
          </button>
        </div>
      )}
      {error && <div className="text-destructive w-full text-[12px]">{error}</div>}
    </div>
  );
}
