import type { LucideIcon } from "lucide-react";

interface StatCardProps {
  label: string;
  value: string;
  sub?: string;
  icon: LucideIcon;
  accent?: "cyan" | "lime" | "amber" | "rose" | "violet" | "slate";
}

const ACCENTS: Record<NonNullable<StatCardProps["accent"]>, string> = {
  cyan: "text-cyan-300 bg-cyan-400/10",
  lime: "text-lime-300 bg-lime-400/10",
  amber: "text-amber-300 bg-amber-400/10",
  rose: "text-rose-300 bg-rose-400/10",
  violet: "text-violet-300 bg-violet-400/10",
  slate: "text-slate-300 bg-slate-400/10",
};

export function StatCard({ label, value, sub, icon: Icon, accent = "slate" }: StatCardProps) {
  return (
    <div className="glass flex items-center gap-3 rounded-2xl px-4 py-3">
      <div className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl ${ACCENTS[accent]}`}>
        <Icon size={18} strokeWidth={2} />
      </div>
      <div className="min-w-0">
        <div className="text-[11px] tracking-wide text-slate-400">{label}</div>
        <div className="font-mono text-xl leading-tight font-semibold text-slate-100 tabular-nums">{value}</div>
        {sub && <div className="text-muted-foreground truncate text-[11px]">{sub}</div>}
      </div>
    </div>
  );
}
