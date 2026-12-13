import { waitReasonText } from "../../i18n/vocab";
import type { RunRecord } from "../../api/models";
import { useTranslation } from "react-i18next";
import { formatDateTime } from "../../lib/format";
import { StatusBadge } from "../ui/StatusBadge";

export function RunHeader({ run }: { run: RunRecord }) {
  const { t } = useTranslation();
  return (
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
      <div>
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-semibold text-slate-100">{run.graph}</h1>
          <StatusBadge status={run.status} />
          <span className="text-muted-foreground font-mono text-[11px]">v{run.graph_version}</span>
        </div>
        <div className="text-muted-foreground mt-0.5 font-mono text-[11px]">
          {run.run_id} · {t("run.started", { time: formatDateTime(run.started_at) })}
          {run.resumed_at.length > 0 && ` · ${t("run.resumed", { count: run.resumed_at.length })}`}
        </div>
      </div>
      {run.status === "waiting" && run.wait_until && (
        <div className="rounded-xl bg-amber-400/10 px-3 py-2 text-[12px] text-amber-200 ring-1 ring-amber-400/30">
          {t("run.quotaWait", { time: formatDateTime(run.wait_until) })}
        </div>
      )}
      {run.status === "paused" && (
        <div className="rounded-xl bg-amber-400/10 px-3 py-2 text-[12px] text-amber-200 ring-1 ring-amber-400/30">
          {t("run.paused", { reason: waitReasonText(run.wait_reason, run.wait_code, run.wait_values) })} (
          <code className="font-mono">resume {run.run_id}</code> {t("run.pausedHint")})
        </div>
      )}
      {run.status === "failed" && run.error && (
        <div className="max-w-xl rounded-xl bg-rose-500/10 px-3 py-2 text-[12px] text-rose-200 ring-1 ring-rose-400/30">
          {run.error}
        </div>
      )}
    </div>
  );
}
