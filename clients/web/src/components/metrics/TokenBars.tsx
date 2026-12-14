import { useTranslation } from "react-i18next";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Bucket } from "../../api/models";
import { formatTokens } from "../../lib/format";
import { AXIS, SERIES } from "../../lib/palette";

const SEGMENTS = [
  { key: "input", color: SERIES.input },
  { key: "cacheRead", color: SERIES.cacheRead },
  { key: "cacheCreation", color: SERIES.cacheCreation },
  { key: "output", color: SERIES.output },
] as const;

/** 名前ごとのトークンを積み上げ横棒で出す（入力はキャッシュ分を除いて分ける） */
export function TokenBars({ buckets, height }: { buckets: Record<string, Bucket>; height?: number }) {
  const { t } = useTranslation();
  const data = Object.entries(buckets)
    .map(([name, bucket]) => {
      const cacheRead = bucket.cache_read_tokens ?? 0;
      const cacheCreation = bucket.cache_creation_tokens ?? 0;
      return {
        name,
        input: Math.max(0, (bucket.input_tokens ?? 0) - cacheRead - cacheCreation),
        cacheRead,
        cacheCreation,
        output: bucket.output_tokens ?? 0,
      };
    })
    .sort(
      (a, b) =>
        b.input + b.cacheRead + b.cacheCreation + b.output - (a.input + a.cacheRead + a.cacheCreation + a.output),
    );

  return (
    <div>
      <ul className="text-muted-foreground mb-1 flex flex-wrap gap-x-4 gap-y-1 px-2 text-[11px]">
        {SEGMENTS.map((segment) => (
          <li key={segment.key} className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full" style={{ background: segment.color }} />
            {t(`metrics.segment.${segment.key}`)}
          </li>
        ))}
      </ul>
      <ResponsiveContainer width="100%" height={height ?? Math.max(160, data.length * 38 + 40)}>
        <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16, top: 4, bottom: 4 }} barCategoryGap={8}>
          <CartesianGrid horizontal={false} stroke={AXIS.grid} />
          <XAxis
            type="number"
            tickFormatter={formatTokens}
            tick={{ fill: AXIS.tick, fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="name"
            width={150}
            tick={{ fill: "var(--foreground)", fontSize: 12 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            cursor={{ fill: "var(--muted)" }}
            contentStyle={{
              background: "var(--popover)",
              border: "1px solid var(--border)",
              borderRadius: 10,
              fontSize: 12,
            }}
            labelStyle={{ color: "var(--foreground)" }}
            itemStyle={{ color: "var(--foreground)" }}
            formatter={(value) => formatTokens(Number(value))}
          />
          {SEGMENTS.map((segment, index) => (
            <Bar
              key={segment.key}
              dataKey={segment.key}
              name={t(`metrics.segment.${segment.key}`)}
              stackId="tokens"
              fill={segment.color}
              stroke="var(--card)"
              strokeWidth={2}
              radius={index === SEGMENTS.length - 1 ? [0, 4, 4, 0] : 0}
              maxBarSize={22}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
