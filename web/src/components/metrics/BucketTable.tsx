import type { Bucket } from "../../api/models";
import { formatDuration, formatTokens, formatUsd } from "../../lib/format";

/** 表で見る（チャートの代わりにも、数を正確に読みたいときにも） */
export function BucketTable({
  buckets,
  nameLabel,
  timeOnly = false,
}: {
  buckets: Record<string, Bucket>;
  nameLabel: string;
  timeOnly?: boolean;
}) {
  const rows = Object.entries(buckets).sort(([, a], [, b]) => b.seconds - a.seconds);
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-[12px]">
        <thead className="text-muted-foreground text-[11px]">
          <tr className="border-b border-white/5">
            <th className="py-2 pr-3 text-left font-medium">{nameLabel}</th>
            <th className="px-3 text-right font-medium">回数</th>
            <th className="px-3 text-right font-medium">時間</th>
            {!timeOnly && <th className="px-3 text-right font-medium">入力</th>}
            {!timeOnly && <th className="px-3 text-right font-medium">うちキャッシュ読み</th>}
            {!timeOnly && <th className="px-3 text-right font-medium">出力</th>}
            {!timeOnly && <th className="px-3 text-right font-medium">額（参考）</th>}
            <th className="pl-3 text-right font-medium">失敗</th>
          </tr>
        </thead>
        <tbody className="font-mono text-slate-300">
          {rows.map(([name, bucket]) => (
            <tr key={name} className="border-b border-white/[0.03] hover:bg-white/[0.02]">
              <td className="py-1.5 pr-3 font-sans text-slate-200">{name}</td>
              <td className="px-3 text-right tabular-nums">{bucket.count}</td>
              <td className="px-3 text-right tabular-nums">{formatDuration(bucket.seconds)}</td>
              {!timeOnly && (
                <>
                  <td className="px-3 text-right tabular-nums">{formatTokens(bucket.input_tokens)}</td>
                  <td className="px-3 text-right tabular-nums">{formatTokens(bucket.cache_read_tokens)}</td>
                  <td className="px-3 text-right tabular-nums">{formatTokens(bucket.output_tokens)}</td>
                  <td className="px-3 text-right tabular-nums">{formatUsd(bucket.cost_usd)}</td>
                </>
              )}
              <td
                className={`pl-3 text-right tabular-nums ${bucket.errors ? "text-rose-300" : "text-muted-foreground"}`}
              >
                {bucket.errors}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
