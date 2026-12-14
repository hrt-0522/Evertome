import { useTranslation } from "react-i18next";
import type { RunData } from "../api/useRunData";
import { Panel } from "../components/ui/Panel";
import { EmptyState } from "../components/ui/EmptyState";

const TONES: Record<string, string> = {
  passed: "text-lime-300",
  done: "text-lime-300",
  ok: "text-lime-300",
  in_progress: "text-cyan-300",
  running: "text-cyan-300",
  needs_human: "text-amber-300",
  blocked: "text-rose-300",
  failed: "text-rose-300",
};

/** この実行の、本の状態の表（例：章ごとの節と合格の条件の数）をそのまま出す */
export function DomainPage({ data }: { data: RunData }) {
  const { t } = useTranslation();
  const table = data.detail?.domain;
  if (!table || table.rows.length === 0)
    return <EmptyState title={t("domain.empty")}>{t("domain.emptyHint")}</EmptyState>;
  return (
    <Panel title={table.title ?? t("domain.title")} bodyClassName="overflow-x-auto p-0">
      <table className="w-full text-[12.5px]">
        <thead className="text-muted-foreground text-[11px]">
          <tr className="border-b border-white/5">
            {table.columns.map((column) => (
              <th key={column} className="px-4 py-2.5 text-left font-medium">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row, rowIndex) => (
            <tr key={rowIndex} className="border-b border-white/[0.03] hover:bg-white/[0.02]">
              {row.map((cell, cellIndex) => {
                const text = cell === null || cell === undefined ? "—" : String(cell);
                return (
                  <td
                    key={cellIndex}
                    className={`px-4 py-1.5 ${TONES[text] ?? "text-slate-300"} ${typeof cell === "number" ? "font-mono tabular-nums" : ""}`}
                  >
                    {text}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}
