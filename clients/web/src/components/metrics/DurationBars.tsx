import { i18n } from "../../i18n";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatDuration } from "../../lib/format";
import { AXIS, SINGLE } from "../../lib/palette";

/** 1 系列だけの横棒（時間）。凡例は出さず、見出しで何の値かを言う */
export function DurationBars({ values }: { values: Record<string, number> }) {
  const data = Object.entries(values)
    .map(([name, seconds]) => ({ name, seconds }))
    .sort((a, b) => b.seconds - a.seconds);
  return (
    <ResponsiveContainer width="100%" height={Math.max(140, data.length * 34 + 40)}>
      <BarChart data={data} layout="vertical" margin={{ left: 8, right: 56, top: 4, bottom: 4 }}>
        <CartesianGrid horizontal={false} stroke={AXIS.grid} />
        <XAxis
          type="number"
          tickFormatter={(v) => formatDuration(Number(v))}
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
          formatter={(value) => [formatDuration(Number(value)), i18n.t("metrics.time")]}
        />
        <Bar
          dataKey="seconds"
          fill={SINGLE}
          radius={[0, 4, 4, 0]}
          maxBarSize={18}
          label={{
            position: "right",
            fill: "var(--muted-foreground)",
            fontSize: 11,
            formatter: (v: unknown) => formatDuration(Number(v)),
          }}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}
