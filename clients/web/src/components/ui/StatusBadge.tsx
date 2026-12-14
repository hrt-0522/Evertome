import { CheckCircle2, CircleDot, Hourglass, OctagonX, PauseCircle, Square } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { RunStatus } from "../../api/models";
import { i18n } from "../../i18n";

const STATUS: Record<RunStatus, { className: string; icon: typeof CircleDot }> = {
  running: { className: "text-primary bg-primary/10 ring-primary/30", icon: CircleDot },
  waiting: { className: "text-warning bg-warning/10 ring-warning/30", icon: Hourglass },
  paused: { className: "text-warning bg-warning/10 ring-warning/30", icon: PauseCircle },
  completed: { className: "text-success bg-success/10 ring-success/30", icon: CheckCircle2 },
  stopped: { className: "text-foreground bg-muted-foreground/10 ring-muted-foreground/30", icon: Square },
  failed: { className: "text-destructive bg-destructive/10 ring-destructive/30", icon: OctagonX },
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
    slate: "text-foreground bg-muted ring-border",
    cyan: "text-primary bg-primary/10 ring-primary/25",
    lime: "text-success bg-success/10 ring-success/25",
    amber: "text-warning bg-warning/10 ring-warning/25",
    rose: "text-destructive bg-destructive/10 ring-destructive/25",
    violet: "text-function bg-function/10 ring-function/25",
  };
  return (
    <span className={`inline-flex items-center rounded-md px-1.5 py-0.5 font-mono text-[11px] ring-1 ${tones[tone]}`}>
      {children}
    </span>
  );
}
