import { CheckCircle2, CircleDot, Hourglass, OctagonX, PauseCircle, Square } from "lucide-react";
import type { RunStatus } from "../../api/models";

const STATUS: Record<RunStatus, { label: string; className: string; icon: typeof CircleDot }> = {
  running: { label: "実行中", className: "text-cyan-300 bg-cyan-400/10 ring-cyan-400/30", icon: CircleDot },
  waiting: { label: "上限待ち", className: "text-amber-300 bg-amber-400/10 ring-amber-400/30", icon: Hourglass },
  paused: { label: "一時停止", className: "text-amber-300 bg-amber-400/10 ring-amber-400/30", icon: PauseCircle },
  completed: { label: "完了", className: "text-lime-300 bg-lime-400/10 ring-lime-400/30", icon: CheckCircle2 },
  stopped: { label: "停止", className: "text-slate-300 bg-slate-400/10 ring-slate-400/30", icon: Square },
  failed: { label: "失敗", className: "text-rose-300 bg-rose-400/10 ring-rose-400/30", icon: OctagonX },
};

export function statusLabel(status: RunStatus): string {
  return (STATUS[status] ?? STATUS.stopped).label;
}

export function StatusBadge({ status }: { status: RunStatus }) {
  const meta = STATUS[status] ?? STATUS.stopped;
  const Icon = meta.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ${meta.className}`}
    >
      <Icon size={12} className={status === "running" ? "blink" : ""} />
      {meta.label}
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
