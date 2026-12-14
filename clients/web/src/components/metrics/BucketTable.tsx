import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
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
  const { t } = useTranslation();
  const rows = Object.entries(buckets).map(([name, bucket]) => ({ name, ...bucket }));
  const columns = [
    column.accessor("name", { header: nameLabel, meta: { className: "text-foreground" } }),
    column.accessor("count", { header: t("metrics.column.count"), meta: NUMBER }),
    column.accessor("seconds", {
      header: t("metrics.column.time"),
      meta: NUMBER,
      cell: (info) => formatDuration(info.getValue()),
    }),
    ...(timeOnly ? [] : tokenColumns(t)),
    errorsColumn(t),
  ];
  return (
    <DataTable
      label={t("metrics.tableLabel", { name: nameLabel })}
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
const NUMBER = { align: "right", className: "font-mono text-foreground tabular-nums" } as const;
function tokenColumns(t: TFunction) {
  return [
    column.accessor("input_tokens", {
      header: t("metrics.column.input"),
      meta: NUMBER,
      cell: (info) => formatTokens(info.getValue()),
    }),
    column.accessor("cache_read_tokens", {
      header: t("metrics.column.cacheRead"),
      meta: NUMBER,
      cell: (info) => formatTokens(info.getValue()),
    }),
    column.accessor("output_tokens", {
      header: t("metrics.column.output"),
      meta: NUMBER,
      cell: (info) => formatTokens(info.getValue()),
    }),
    column.accessor("cost_usd", {
      header: t("metrics.column.cost"),
      meta: NUMBER,
      cell: (info) => formatUsd(info.getValue()),
    }),
  ];
}

function errorsColumn(t: TFunction) {
  return column.accessor("errors", {
    header: t("metrics.column.errors"),
    meta: NUMBER,
    cell: (info) => (
      <span className={info.getValue() ? "text-destructive" : "text-muted-foreground"}>{info.getValue()}</span>
    ),
  });
}
