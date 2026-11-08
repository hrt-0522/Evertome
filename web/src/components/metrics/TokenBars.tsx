import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Bucket } from "../../api/types";
import { formatTokens } from "../../lib/format";
import { AXIS, SERIES } from "../../lib/palette";

const SEGMENTS = [
  { key: "input", label: "入力（キャッシュ外）", color: SERIES.input },
  { key: "cacheRead", label: "キャッシュ読み", color: SERIES.cacheRead },
  { key: "cacheCreation", label: "キャッシュ作成", color: SERIES.cacheCreation },
  { key: "output", label: "出力", color: SERIES.output },
] as const;

/** 名前ごとのトークンを積み上げ横棒で出す（入力はキャッシュ分を除いて分ける） */
export function TokenBars({ buckets, height }: { buckets: Record<string, Bucket>; height?: number }) {
  const data = Object.entries(buckets)
    .map(([name, bucket]) => {
      const cacheRead = bucket["gen_ai.usage.cache_read.input_tokens"] ?? 0;
      const cacheCreation = bucket["gen_ai.usage.cache_creation.input_tokens"] ?? 0;
      return {
        name,
        input: Math.max(0, (bucket["gen_ai.usage.input_tokens"] ?? 0) - cacheRead - cacheCreation),
        cacheRead,
        cacheCreation,
        output: bucket["gen_ai.usage.output_tokens"] ?? 0,
      };
    })
    .sort(
      (a, b) =>
        b.input + b.cacheRead + b.cacheCreation + b.output - (a.input + a.cacheRead + a.cacheCreation + a.output),
    );

  return (
    <div>
      <ul className="mb-1 flex flex-wrap gap-x-4 gap-y-1 px-2 text-[11px] text-slate-400">
        {SEGMENTS.map((segment) => (
          <li key={segment.key} className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full" style={{ background: segment.color }} />
            {segment.label}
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
            tick={{ fill: "#cbd5e1", fontSize: 12 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            cursor={{ fill: "rgba(255,255,255,0.04)" }}
            contentStyle={{
              background: "#0f1522",
              border: "1px solid rgba(255,255,255,0.08)",
              borderRadius: 10,
              fontSize: 12,
            }}
            labelStyle={{ color: "#e2e8f0" }}
            itemStyle={{ color: "#cbd5e1" }}
            formatter={(value) => formatTokens(Number(value))}
          />
          {SEGMENTS.map((segment, index) => (
            <Bar
              key={segment.key}
              dataKey={segment.key}
              name={segment.label}
              stackId="tokens"
              fill={segment.color}
              stroke="#0a0e16"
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
