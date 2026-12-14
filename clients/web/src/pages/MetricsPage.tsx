import { useTranslation } from "react-i18next";
import type { RunData } from "../api/useRunData";
import { BucketTable } from "../components/metrics/BucketTable";
import { DurationBars } from "../components/metrics/DurationBars";
import { TokenBars } from "../components/metrics/TokenBars";
import { Panel } from "../components/ui/Panel";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDuration } from "../lib/format";

export function MetricsPage({ data }: { data: RunData }) {
  const { t } = useTranslation();
  const metrics = data.metrics;
  if (!metrics) return <EmptyState title={t("metrics.loading")} />;
  if (Object.keys(metrics.by_role).length === 0) return <EmptyState title={t("metrics.noSessions")} />;

  const seconds = Object.fromEntries(Object.entries(metrics.by_role).map(([name, bucket]) => [name, bucket.seconds]));
  const waitTotal = Object.values(metrics.waits).reduce((sum, value) => sum + value, 0);

  return (
    <div className="space-y-4">
      <div className="grid gap-4 xl:grid-cols-2">
        <Panel title={t("metrics.roleTokens")}>
          <TokenBars buckets={metrics.by_role} />
        </Panel>
        <Panel title={t("metrics.roleTime")}>
          <DurationBars values={seconds} />
        </Panel>
      </div>
      <Panel title={t("metrics.roleTable")}>
        <BucketTable buckets={metrics.by_role} nameLabel={t("metrics.role")} />
      </Panel>
      {Object.entries(metrics.by_context).map(([key, buckets]) => (
        <Panel key={key} title={t("metrics.byKey", { key })}>
          <div className="grid gap-4 xl:grid-cols-[1fr_1fr]">
            <TokenBars buckets={buckets} />
            <BucketTable buckets={buckets} nameLabel={key} />
          </div>
        </Panel>
      ))}
      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <Panel title={t("metrics.tools")}>
          <BucketTable buckets={metrics.tools} nameLabel={t("metrics.tool")} timeOnly />
        </Panel>
        <Panel title={t("metrics.waits", { time: formatDuration(waitTotal) })}>
          {waitTotal === 0 ? (
            <div className="text-muted-foreground text-[12px]">{t("metrics.noWaits")}</div>
          ) : (
            <DurationBars values={metrics.waits} />
          )}
        </Panel>
      </div>
      <Panel title={t("metrics.byNode")}>
        <BucketTable buckets={metrics.by_node} nameLabel={t("metrics.node")} />
      </Panel>
    </div>
  );
}
