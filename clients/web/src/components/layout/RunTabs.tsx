import { Link } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { BarChart3, Bot, ListTree, Table2, Waypoints } from "lucide-react";
import { TABS, TAB_LABELS, type Tab, runLink } from "../../lib/router";

const TAB_ICONS: Record<Tab, typeof Waypoints> = {
  overview: Waypoints,
  trace: ListTree,
  metrics: BarChart3,
  roles: Bot,
  domain: Table2,
};

/**
 * 実行 1 つの中のタブ。左の案内を 3 段にせず、詳細ページのタブにした（#353、ADR 0048）。
 * 押すと URL が変わるのでリンクにする。知らせを受け取れているかも右に出す。
 */
export function RunTabs({
  bookId,
  runId,
  tab,
  connected,
}: {
  bookId: string;
  runId: string;
  tab: Tab;
  connected: boolean;
}) {
  const { t } = useTranslation();
  return (
    <div className="border-border mb-4 flex items-end justify-between border-b">
      <nav aria-label={t("run.tabs")} className="flex gap-1 text-[13px]">
        {TABS.map((key) => {
          const Icon = TAB_ICONS[key];
          const active = key === tab;
          return (
            <Link
              key={key}
              {...runLink(bookId, runId, key)}
              aria-current={active ? "page" : undefined}
              className={`-mb-px flex items-center gap-1.5 border-b-2 px-3 py-2 transition-colors ${
                active
                  ? "border-primary text-primary"
                  : "text-muted-foreground hover:border-border hover:text-foreground border-transparent"
              }`}
            >
              <Icon size={15} className="shrink-0" />
              {TAB_LABELS[key]}
            </Link>
          );
        })}
      </nav>
      <div className="text-muted-foreground mb-2 flex items-center gap-2 text-[11px]" role="status">
        <span
          aria-hidden="true"
          className={`h-2 w-2 shrink-0 rounded-full ${connected ? "bg-success shadow-[0_0_8px_var(--success)]" : "bg-secondary"}`}
        />
        {connected ? t("run.live") : t("run.offline")}
      </div>
    </div>
  );
}
