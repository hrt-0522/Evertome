import { Link } from "@tanstack/react-router";
import { ArrowRight, BookOpen, CircleX, Coins, Loader, Plus, UserRound } from "lucide-react";
import { useState } from "react";
import { LoginNotice } from "./BooksPage";
import { useTranslation } from "react-i18next";
import { graphName } from "../i18n/vocab";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis } from "recharts";
import { useBooks, useDailyUsage, useStatus, useTraces } from "../api/hooks";
import { Panel } from "../components/ui/Panel";
import { StatCard } from "../components/ui/StatCard";
import { yourTurnTitle } from "../i18n/vocab";
import { yourTurnTarget } from "../lib/bookOverview";
import { deliverySummary, localDay, recentProblems, statusSummary } from "../lib/consoleHome";
import { costByDay, monthCost } from "../lib/usage";
import { formatDateTime, formatUsd } from "../lib/format";
import { AXIS, SINGLE } from "../lib/palette";
import { recentBooks } from "../lib/recentBooks";
import {
  type PageLink,
  type Platform,
  PLATFORMS,
  PLATFORM_LABELS,
  SHELL_LABELS,
  bookLink,
  booksLink,
  platformLink,
  statusLink,
  traceLink,
  tracesLink,
} from "../lib/router";
import { placeText } from "../lib/statusBoard";
import { PLATFORM_ICONS } from "./PlatformPage";

const COST_DAYS = 14;
const LIST_LIMIT = 5;

function MoreLink({ link, label }: { link: PageLink; label: string }) {
  return (
    <Link {...link} className="text-primary flex items-center gap-1 text-[12px] font-medium hover:underline">
      {label}
      <ArrowRight size={12} />
    </Link>
  );
}

/** まだ読めていない（#737）。0 件や「ありません」と読み違えないように、読めた結果とは別に出す。 */
function Unread({ error }: { error: string | null }) {
  const { t } = useTranslation();
  return (
    <p className={`text-[13px] ${error ? "text-destructive" : "text-muted-foreground"}`}>
      {error ?? t("common.loading")}
    </p>
  );
}

/**
 * Console Home（#515、ADR 0100）。AWS のコンソールのホームにならい、全部の本と 4 つの基盤の今を 1 枚で見せ、
 * 気になるところから中へ入れるようにする。決め方はサーバー（状態・トレース・実行）で、ここは並べるだけ。
 */
export function ConsoleHomePage() {
  const { t } = useTranslation();
  const [now] = useState(() => new Date());
  const yesterday = localDay(new Date(now.getTime() - 24 * 60 * 60 * 1000));
  const statusQuery = useStatus();
  const status = statusQuery.data;
  const { data: books } = useBooks();
  const traces = useTraces(null, { since: yesterday });
  const usageQuery = useDailyUsage(now);
  const usage = usageQuery.data;

  const rows = status?.items ?? [];
  const summary = statusSummary(rows);
  const delivery = deliverySummary(rows);
  const problems = recentProblems(traces.items ?? [], now);
  const days = costByDay(usage?.days ?? [], now, COST_DAYS);
  const month = monthCost(usage?.days ?? [], now);
  const progress = new Map((books ?? []).map((book) => [book.book.id, book.writing?.counts ?? null]));
  const recent = recentBooks().filter((id) => progress.has(id));
  const nameOf = new Map((books ?? []).map((book) => [book.book.id, book.book.name]));

  const unread = "…";
  const platformLines: Record<Platform, string[]> = {
    generation: status
      ? [
          t("home.generation.running", { count: summary.running }),
          t("home.generation.setAside", { count: summary.setAside }),
        ]
      : [unread],
    evaluation: [t("home.evaluation.byBook")],
    observability: traces.items
      ? [
          t("home.observability.traces", { count: traces.items.length }),
          t("home.observability.problems", { count: problems.length }),
        ]
      : [unread],
    delivery: status
      ? [
          t("home.delivery.published", { count: delivery.published }),
          t("home.delivery.withChanges", { count: delivery.withChanges }),
          t("home.delivery.backupBehind", { count: delivery.backupBehind }),
        ]
      : [unread],
  };

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <LoginNotice />
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-0 flex-1">
          <h1 className="text-foreground text-[22px] font-semibold">{SHELL_LABELS.home}</h1>
          <p className="text-muted-foreground mt-1 text-[13px]">{t("home.about")}</p>
        </div>
        <Link
          {...booksLink()}
          className="bg-primary text-primary-foreground inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[13px] font-semibold"
        >
          <Plus size={15} />
          {t("home.newBook")}
        </Link>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          icon={Loader}
          accent="cyan"
          label={t("home.kpi.running")}
          value={status ? `${summary.running} / ${summary.total}` : unread}
          sub={status ? t("home.kpi.runningSub", { total: summary.total }) : undefined}
        />
        <StatCard
          icon={UserRound}
          accent="amber"
          label={t("home.kpi.yourTurn")}
          value={status ? String(status.your_turn) : unread}
        />
        <StatCard
          icon={CircleX}
          accent="rose"
          label={t("home.kpi.problems")}
          value={traces.items ? String(problems.length) : unread}
          sub={status ? t("home.kpi.setAside", { count: summary.setAside }) : undefined}
        />
        <StatCard
          icon={Coins}
          accent="violet"
          label={t("home.kpi.cost")}
          value={usage ? formatUsd(month) : unread}
          sub={t("home.kpi.costNote")}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.25fr_1fr]">
        <div className="space-y-4">
          <Panel
            title={t("home.yourTurn")}
            actions={<MoreLink link={statusLink({ wait: "person" })} label={SHELL_LABELS.status} />}
          >
            {!status ? (
              <Unread error={statusQuery.error} />
            ) : summary.yourTurn.length === 0 ? (
              <p className="text-muted-foreground text-[13px]">{t("home.noYourTurn")}</p>
            ) : (
              <ul className="divide-border divide-y">
                {summary.yourTurn.slice(0, LIST_LIMIT).map((entry) => {
                  const target = yourTurnTarget(entry.bookId, entry.item.id);
                  const title = yourTurnTitle(entry.item.id, entry.item.title);
                  const text =
                    entry.item.count === null ? title : t("status.countSuffix", { title, count: entry.item.count });
                  return (
                    <li key={`${entry.bookId}-${entry.item.id}`}>
                      <Link
                        {...(target.link ?? bookLink(entry.bookId))}
                        hash={target.anchor}
                        className="hover:bg-muted flex items-center gap-3 rounded-lg px-1 py-2 text-[13px]"
                      >
                        <span className="text-foreground min-w-0 flex-1 truncate">{text}</span>
                        <span className="text-muted-foreground truncate text-[12px]">{entry.title}</span>
                        <ArrowRight size={13} className="text-muted-foreground shrink-0" />
                      </Link>
                    </li>
                  );
                })}
              </ul>
            )}
          </Panel>
          <Panel title={t("home.active")} actions={<MoreLink link={booksLink()} label={SHELL_LABELS.books} />}>
            {!status ? (
              <Unread error={statusQuery.error} />
            ) : summary.active.length === 0 ? (
              <p className="text-muted-foreground text-[13px]">{t("home.noActive")}</p>
            ) : (
              <ul className="divide-border divide-y">
                {summary.active.map((row) => {
                  const counts = progress.get(row.book_id);
                  const total = counts ? counts.passed + counts.needs_human + counts.todo : 0;
                  return (
                    <li key={row.book_id} className="flex items-center gap-3 py-2 text-[13px]">
                      <span
                        aria-hidden="true"
                        className={`size-2 shrink-0 rounded-full ${row.alive ? "bg-primary blink" : "bg-warning"}`}
                      />
                      <Link
                        {...bookLink(row.book_id)}
                        className="text-foreground min-w-0 truncate font-medium hover:underline"
                      >
                        {row.title}
                      </Link>
                      {row.phase && (
                        <span className="bg-primary/10 text-primary shrink-0 rounded px-1.5 text-[11px]">
                          {graphName(row.phase, row.phase_label)}
                        </span>
                      )}
                      <span className="text-muted-foreground min-w-0 flex-1 truncate text-[12px]">
                        {row.alive ? placeText(row.place) : t("home.wantedStopped")}
                      </span>
                      {counts && total > 0 && (
                        <span className="text-muted-foreground shrink-0 font-mono text-[11px]">
                          {t("home.chapters", { passed: counts.passed, total })}
                        </span>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
          </Panel>
        </div>
        <div className="space-y-4">
          <Panel
            title={t("home.problems")}
            actions={<MoreLink link={tracesLink({ since: yesterday })} label={SHELL_LABELS.traces} />}
          >
            {!traces.items ? (
              <Unread error={traces.error} />
            ) : problems.length === 0 ? (
              <p className="text-muted-foreground text-[13px]">{t("home.noProblems")}</p>
            ) : (
              <ul className="divide-border divide-y">
                {problems.slice(0, LIST_LIMIT).map((trace) => (
                  <li key={`${trace.book_id}-${trace.id}`}>
                    <Link
                      {...traceLink(trace.book_id, trace.id)}
                      className="hover:bg-muted flex items-center gap-3 rounded-lg px-1 py-2 text-[13px]"
                    >
                      <span className="bg-destructive/10 text-destructive shrink-0 rounded px-1.5 text-[11px]">
                        {t(`home.result.${trace.result === "error" ? "error" : "failed"}`)}
                      </span>
                      <span className="text-foreground min-w-0 flex-1 truncate">{trace.label}</span>
                      <span className="text-muted-foreground truncate text-[12px]">
                        {t("home.bookAt", { book: trace.book_name, time: formatDateTime(trace.start_time) })}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
          <Panel title={t("home.costChart", { days: COST_DAYS })}>
            <div className="h-28" role="img" aria-label={t("home.costChartLabel", { days: COST_DAYS })}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={days} margin={{ top: 4, right: 0, bottom: 0, left: 0 }}>
                  <XAxis
                    dataKey="day"
                    tickFormatter={(day: string) => day.slice(8)}
                    tick={{ fill: AXIS.tick, fontSize: 10 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: "var(--muted)" }}
                    formatter={(value) => formatUsd(Number(value))}
                    contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 8 }}
                  />
                  <Bar dataKey="cost" fill={SINGLE} radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Panel>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {PLATFORMS.map((platform) => {
          const Icon = PLATFORM_ICONS[platform];
          return (
            <Link
              key={platform}
              {...platformLink(platform)}
              className="bg-card border-border hover:border-primary/40 rounded-2xl border p-4"
            >
              <div className="text-foreground mb-2 flex items-center gap-2 text-[14px] font-semibold">
                <Icon size={16} className="text-primary" />
                {PLATFORM_LABELS[platform]}
                <ArrowRight size={13} className="text-primary ml-auto" />
              </div>
              <ul className="text-muted-foreground space-y-0.5 text-[12.5px]">
                {platformLines[platform].map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </Link>
          );
        })}
      </div>

      {recent.length > 0 && (
        <Panel title={t("home.recent")}>
          <ul className="flex flex-wrap gap-2">
            {recent.map((id) => (
              <li key={id}>
                <Link
                  {...bookLink(id)}
                  className="border-border hover:bg-muted text-foreground flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[12.5px]"
                >
                  <BookOpen size={13} className="text-muted-foreground" />
                  {nameOf.get(id) ?? id}
                </Link>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </div>
  );
}
