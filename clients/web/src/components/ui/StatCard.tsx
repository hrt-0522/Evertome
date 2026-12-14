import type { LucideIcon } from "lucide-react";

interface StatCardProps {
  label: string;
  value: string;
  sub?: string;
  icon: LucideIcon;
  accent?: "cyan" | "lime" | "amber" | "rose" | "violet" | "slate";
}

const ACCENTS: Record<NonNullable<StatCardProps["accent"]>, string> = {
  cyan: "text-primary bg-primary/10",
  lime: "text-success bg-success/10",
  amber: "text-warning bg-warning/10",
  rose: "text-destructive bg-destructive/10",
  violet: "text-function bg-function/10",
  slate: "text-foreground bg-muted-foreground/10",
};

export function StatCard({ label, value, sub, icon: Icon, accent = "slate" }: StatCardProps) {
  return (
    <div className="glass flex items-center gap-3 rounded-2xl px-4 py-3">
      <div className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl ${ACCENTS[accent]}`}>
        <Icon size={18} strokeWidth={2} />
      </div>
      <div className="min-w-0">
        <div className="text-muted-foreground text-[11px] tracking-wide">{label}</div>
        <div className="text-foreground font-mono text-xl leading-tight font-semibold tabular-nums">{value}</div>
        {sub && <div className="text-muted-foreground truncate text-[11px]">{sub}</div>}
      </div>
    </div>
  );
}
