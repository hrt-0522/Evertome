import type { ReactNode } from "react";

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="grid place-items-center rounded-2xl border border-dashed border-white/10 px-6 py-14 text-center">
      <div className="text-sm font-medium text-slate-300">{title}</div>
      {children && <div className="text-muted-foreground mt-1 max-w-md text-[13px]">{children}</div>}
    </div>
  );
}
