import type { Bucket } from "../../api/models";
import { formatDuration, formatTokens, formatUsd } from "../../lib/format";
import { DataTable, dataColumns } from "../ui/DataTable";

/** 表で見る（チャートの代わりにも、数を正確に読みたいときにも）。見出しを押すと並べ替える（#371） */
export function BucketTable({
  buckets,
  nameLabel,
  timeOnly = false,
}: {
  buckets: Record<string, Bucket>;
  nameLabel: string;
  timeOnly?: boolean;
}) {
  const rows = Object.entries(buckets).map(([name, bucket]) => ({ name, ...bucket }));
  const columns = [
    column.accessor("name", { header: nameLabel, meta: { className: "text-slate-200" } }),
    column.accessor("count", { header: "回数", meta: NUMBER }),
    column.accessor("seconds", { header: "時間", meta: NUMBER, cell: (info) => formatDuration(info.getValue()) }),
    ...(timeOnly ? [] : TOKEN_COLUMNS),
    ERRORS_COLUMN,
  ];
  return (
    <DataTable
      label={`${nameLabel}ごとの集計`}
      data={rows}
      columns={columns}
      getRowId={(row) => row.name}
      initialSorting={[{ id: "seconds", desc: true }]}
      className="text-[12px]"
    />
  );
}

type BucketRow = Bucket & { name: string };
const column = dataColumns<BucketRow>();
const NUMBER = { align: "right", className: "font-mono text-slate-300 tabular-nums" } as const;
const TOKEN_COLUMNS = [
  column.accessor("input_tokens", { header: "入力", meta: NUMBER, cell: (info) => formatTokens(info.getValue()) }),
  column.accessor("cache_read_tokens", {
    header: "うちキャッシュ読み",
    meta: NUMBER,
    cell: (info) => formatTokens(info.getValue()),
  }),
  column.accessor("output_tokens", { header: "出力", meta: NUMBER, cell: (info) => formatTokens(info.getValue()) }),
  column.accessor("cost_usd", { header: "額（参考）", meta: NUMBER, cell: (info) => formatUsd(info.getValue()) }),
];
const ERRORS_COLUMN = column.accessor("errors", {
  header: "失敗",
  meta: NUMBER,
  cell: (info) => (
    <span className={info.getValue() ? "text-rose-300" : "text-muted-foreground"}>{info.getValue()}</span>
  ),
});
