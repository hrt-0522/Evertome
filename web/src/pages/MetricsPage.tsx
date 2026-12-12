import type { RunData } from "../api/useRunData";
import { BucketTable } from "../components/metrics/BucketTable";
import { DurationBars } from "../components/metrics/DurationBars";
import { TokenBars } from "../components/metrics/TokenBars";
import { Panel } from "../components/ui/Panel";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDuration } from "../lib/format";

export function MetricsPage({ data }: { data: RunData }) {
  const metrics = data.metrics;
  if (!metrics) return <EmptyState title="集計を読んでいます" />;
  if (Object.keys(metrics.by_role).length === 0) return <EmptyState title="エージェントのセッションはまだありません" />;

  const seconds = Object.fromEntries(Object.entries(metrics.by_role).map(([name, bucket]) => [name, bucket.seconds]));
  const waitTotal = Object.values(metrics.waits).reduce((sum, value) => sum + value, 0);

  return (
    <div className="space-y-4">
      <div className="grid gap-4 xl:grid-cols-2">
        <Panel title="役ごとのトークン">
          <TokenBars buckets={metrics.by_role} />
        </Panel>
        <Panel title="役ごとの作業時間">
          <DurationBars values={seconds} />
        </Panel>
      </div>
      <Panel title="役ごと（表）">
        <BucketTable buckets={metrics.by_role} nameLabel="役" />
      </Panel>
      {Object.entries(metrics.by_context).map(([key, buckets]) => (
        <Panel key={key} title={`${key} ごと`}>
          <div className="grid gap-4 xl:grid-cols-[1fr_1fr]">
            <TokenBars buckets={buckets} />
            <BucketTable buckets={buckets} nameLabel={key} />
          </div>
        </Panel>
      ))}
      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <Panel title="ツール">
          <BucketTable buckets={metrics.tools} nameLabel="ツール" timeOnly />
        </Panel>
        <Panel title={`利用枠の上限で待った時間（計 ${formatDuration(waitTotal)}）`}>
          {waitTotal === 0 ? (
            <div className="text-muted-foreground text-[12px]">待ちはありません</div>
          ) : (
            <DurationBars values={metrics.waits} />
          )}
        </Panel>
      </div>
      <Panel title="ノードごと">
        <BucketTable buckets={metrics.by_node} nameLabel="グラフ:ノード" />
      </Panel>
    </div>
  );
}
