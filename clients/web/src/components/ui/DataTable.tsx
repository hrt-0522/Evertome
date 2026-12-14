import { useTranslation } from "react-i18next";
import {
  type ColumnDef,
  type RowData,
  type SortingState,
  createColumnHelper,
  createFilteredRowModel,
  createSortedRowModel,
  filterFn_includesString,
  globalFilteringFeature,
  columnFilteringFeature,
  rowSortingFeature,
  sortFn_alphanumeric,
  sortFn_basic,
  sortFn_datetime,
  sortFn_text,
  tableFeatures,
  useTable,
} from "@tanstack/react-table";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { type ReactNode, useState } from "react";
import { cn } from "../../lib/cn";
import { Input } from "./input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./table";

/**
 * 一覧の表（ui.md 3 節の「一覧」の型。#371、ADR 0053）。TanStack Table で、列の見出しを押すと並べ替え、
 * 探す欄（searchLabel を渡したとき）で全部の列の文字から絞り込む。見た目は基本の部品の表（table.tsx）。
 */
const features = tableFeatures({
  rowSortingFeature,
  columnFilteringFeature,
  globalFilteringFeature,
  sortedRowModel: createSortedRowModel(),
  filteredRowModel: createFilteredRowModel(),
  sortFns: { alphanumeric: sortFn_alphanumeric, basic: sortFn_basic, datetime: sortFn_datetime, text: sortFn_text },
  filterFns: { includesString: filterFn_includesString },
  columnMeta: {} as {
    /** 数の列は右に寄せる */
    align?: "left" | "right";
    /** 列の見出しとセルに足すクラス */
    className?: string;
  },
});

type Features = typeof features;
export type DataColumn<TData extends RowData> = ColumnDef<Features, TData, never>;

/** 列の作り方（accessor・display）。型は表の機能（並べ替え・絞り込み）と合わせてある */
export function dataColumns<TData extends RowData>() {
  return createColumnHelper<Features, TData>();
}

interface DataTableProps<TData extends RowData> {
  /** 表の名前（読み上げで使う。見出しと同じ言葉にする） */
  label: string;
  data: TData[];
  // 列ごとに値の型が違うので、ここでは値の型を問わない
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  columns: ColumnDef<Features, TData, any>[];
  initialSorting?: SortingState;
  /** 渡すと、探す欄を出す（欄の名札） */
  searchLabel?: string;
  getRowId?: (row: TData) => string;
  rowClassName?: (row: TData) => string;
  /** 行に付ける data- の属性（画面テストや、ほかの部品が行を見つけるため） */
  rowData?: (row: TData) => Record<`data-${string}`, string>;
  /** 行がないときの文 */
  empty?: ReactNode;
  className?: string;
}

export function DataTable<TData extends RowData>({
  label,
  data,
  columns,
  initialSorting = [],
  searchLabel,
  getRowId,
  rowClassName,
  rowData,
  empty,
  className,
}: DataTableProps<TData>) {
  const { t } = useTranslation();
  const [sorting, setSorting] = useState<SortingState>(initialSorting);
  const [globalFilter, setGlobalFilter] = useState("");
  const table = useTable({
    features,
    data,
    columns,
    getRowId: getRowId ? (row) => getRowId(row) : undefined,
    state: { sorting, globalFilter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    globalFilterFn: "includesString",
  });
  const rows = table.getRowModel().rows;

  return (
    <div className={cn("space-y-2", className)}>
      {searchLabel && (
        <div className="flex items-center gap-2 px-1">
          <Input
            type="search"
            aria-label={searchLabel}
            placeholder={searchLabel}
            value={globalFilter}
            onChange={(event) => setGlobalFilter(event.target.value)}
            className="max-w-xs"
          />
          <span role="status" className="text-muted-foreground text-[12px]">
            {t("table.rows", { count: rows.length })}
          </span>
        </div>
      )}
      <Table aria-label={label}>
        <TableHeader>
          {table.getHeaderGroups().map((group) => (
            <TableRow key={group.id}>
              {group.headers.map((header) => {
                const meta = header.column.columnDef.meta;
                const sorted = header.column.getIsSorted();
                return (
                  <TableHead
                    key={header.id}
                    aria-sort={sorted ? (sorted === "asc" ? "ascending" : "descending") : undefined}
                    className={cn(meta?.align === "right" && "text-right", meta?.className)}
                  >
                    {header.isPlaceholder ? null : header.column.getCanSort() ? (
                      <button
                        type="button"
                        onClick={header.column.getToggleSortingHandler()}
                        className={cn(
                          "hover:text-foreground focus-visible:ring-ring inline-flex items-center gap-1 rounded focus-visible:ring-2 focus-visible:outline-none",
                          meta?.align === "right" && "flex-row-reverse",
                        )}
                      >
                        <table.FlexRender header={header} />
                        {sorted === "asc" ? (
                          <ArrowUp size={12} aria-hidden="true" />
                        ) : sorted === "desc" ? (
                          <ArrowDown size={12} aria-hidden="true" />
                        ) : (
                          <ArrowUpDown size={12} aria-hidden="true" className="opacity-50" />
                        )}
                      </button>
                    ) : (
                      <table.FlexRender header={header} />
                    )}
                  </TableHead>
                );
              })}
            </TableRow>
          ))}
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.id} className={rowClassName?.(row.original)} {...rowData?.(row.original)}>
              {row.getAllCells().map((cell) => {
                const meta = cell.column.columnDef.meta;
                return (
                  <TableCell key={cell.id} className={cn(meta?.align === "right" && "text-right", meta?.className)}>
                    <table.FlexRender cell={cell} />
                  </TableCell>
                );
              })}
            </TableRow>
          ))}
          {rows.length === 0 && empty && (
            <TableRow>
              <TableCell colSpan={table.getAllLeafColumns().length} className="text-muted-foreground py-8 text-center">
                {empty}
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </div>
  );
}
