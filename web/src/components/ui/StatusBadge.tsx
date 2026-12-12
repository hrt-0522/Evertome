import { CheckCircle2, CircleDot, Hourglass, OctagonX, PauseCircle, Square } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { RunStatus } from "../../api/models";
import { i18n } from "../../i18n";

const STATUS: Record<RunStatus, { className: string; icon: typeof CircleDot }> = {
  running: { className: "text-cyan-300 bg-cyan-400/10 ring-cyan-400/30", icon: CircleDot },
  waiting: { className: "text-amber-300 bg-amber-400/10 ring-amber-400/30", icon: Hourglass },
  paused: { className: "text-amber-300 bg-amber-400/10 ring-amber-400/30", icon: PauseCircle },
  completed: { className: "text-lime-300 bg-lime-400/10 ring-lime-400/30", icon: CheckCircle2 },
  stopped: { className: "text-slate-300 bg-slate-400/10 ring-slate-400/30", icon: Square },
  failed: { className: "text-rose-300 bg-rose-400/10 ring-rose-400/30", icon: OctagonX },
};

export function statusLabel(status: RunStatus): string {
  return i18n.t(`runStatus.${status in STATUS ? status : "stopped"}`);
}

export function StatusBadge({ status }: { status: RunStatus }) {
  useTranslation(); // 言語を変えたら描き直す
  const meta = STATUS[status] ?? STATUS.stopped;
  const Icon = meta.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ${meta.className}`}
    >
      <Icon size={12} className={status === "running" ? "blink" : ""} />
      {statusLabel(status)}
    </span>
  );
}

export function Pill({
  children,
  tone = "slate",
}: {
  children: React.ReactNode;
  tone?: "slate" | "cyan" | "lime" | "amber" | "rose" | "violet";
}) {
  const tones = {
    slate: "text-slate-300 bg-white/5 ring-white/10",
    cyan: "text-cyan-300 bg-cyan-400/10 ring-cyan-400/25",
    lime: "text-lime-300 bg-lime-400/10 ring-lime-400/25",
    amber: "text-amber-300 bg-amber-400/10 ring-amber-400/25",
    rose: "text-rose-300 bg-rose-400/10 ring-rose-400/25",
    violet: "text-violet-300 bg-violet-400/10 ring-violet-400/25",
  };
  return (
    <span className={`inline-flex items-center rounded-md px-1.5 py-0.5 font-mono text-[11px] ring-1 ${tones[tone]}`}>
      {children}
    </span>
  );
}
