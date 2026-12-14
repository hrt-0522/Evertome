import { Link } from "@tanstack/react-router";
import {
  Activity,
  ArrowRight,
  BookOpen,
  ClipboardCheck,
  Coins,
  Hourglass,
  ListTree,
  Loader,
  PauseCircle,
  Rocket,
  ShieldAlert,
  Timer,
  UserRound,
  XCircle,
} from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useBooks, useLibraryRuns, useScoreTrends, useStatus, useTraces } from "../../api/hooks";
import type { BookStatusRow, StatusPublish } from "../../api/models";
import { i18n } from "../../i18n";
import { graphName, traceName } from "../../i18n/vocab";
import { roleLabel } from "../../lib/bookOverview";
import { costByDay, deliverySummary, localDay, statusSummary } from "../../lib/consoleHome";
import { formatClock, formatDateTime, formatDuration, formatUsd } from "../../lib/format";
import { generationSummary, observabilitySummary, scoreRow } from "../../lib/platformSummary";
import { placeText, backupText } from "../../lib/statusBoard";
import {
  type PageLink,
  type Platform,
  SHELL_LABELS,
  bookLink,
  releasesLink,
  scoresLink,
  statusLink,
  traceLink,
  tracesLink,
} from "../../lib/router";
import { RESULT_STYLE } from "../../pages/TracesPage";
import { Panel } from "../ui/Panel";
import { StatCard } from "../ui/StatCard";

/**
 * 基盤のトップの、本をまたいだ要約（#514、ADR 0102）。AWS の各サービスのダッシュボードにならい、
 * 上に数字、下に欄を並べる。数え方は lib/platformSummary.ts と lib/consoleHome.ts。
 */
export function PlatformSummary({ platform }: { platform: Platform }) {
  switch (platform) {
    case "generation":
      return <GenerationSummary />;
    case "evaluation":
      return <EvaluationSummary />;
    case "observability":
      return <ObservabilitySummary />;
    case "delivery":
      return <DeliverySummary />;
  }
}

/** 仕事の単位（chapter・revision）の名前。知らない単位は ID のまま */
function unitName(unit: string): string {
  if (unit === "chapter") return i18n.t("platformSummary.observability.unit.chapter");
  if (unit === "revision") return i18n.t("platformSummary.observability.unit.revision");
  return unit;
}

function useNowSnapshot(): Date {
  const [now] = useState(() => new Date());
  return now;
}

function Kpis({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();
  return (
    <section
      aria-label={t("platformSummary.kpis")}
      className="grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] gap-3"
    >
      {children}
    </section>
  );
}

function MoreLink({ link, label }: { link: PageLink; label: string }) {
  return (
    <Link {...link} className="text-primary flex items-center gap-1 text-[12px] font-medium hover:underline">
      {label}
      <ArrowRight aria-hidden="true" size={12} />
    </Link>
  );
}

function Empty({ children }: { children: React.ReactNode }) {
  return <p className="text-muted-foreground text-[12.5px]">{children}</p>;
}

function ObservabilitySummary() {
  const { t } = useTranslation();
  const now = useNowSnapshot();
  const since = localDay(new Date(now.getTime() - 24 * 60 * 60 * 1000));
  const traces = useTraces(null, { since });
  const { data: books } = useBooks();
  const { data: board } = useStatus();
  const bookIds = useMemo(() => (books ?? []).map((summary) => summary.book.id), [books]);
  const { runs } = useLibraryRuns(bookIds);
  const items = traces.items ?? [];
  const summary = observabilitySummary(items);
  const today = costByDay(runs, now, 1)[0]?.cost ?? 0;
  const quotaWaits = (board?.items ?? []).flatMap((row) =>
    row.waits.filter((wait) => wait.kind === "quota").map((wait) => ({ row, wait })),
  );
  const maxRole = Math.max(1, ...summary.roles.map((role) => role.count));

  return (
    <>
      <Kpis>
        <StatCard
          icon={ListTree}
          label={t("platformSummary.observability.traces")}
          value={String(summary.total)}
          sub={summary.byUnit
            .map((item) => t("platformSummary.observability.byUnit", { unit: unitName(item.unit), count: item.count }))
            .join(" · ")}
          accent="cyan"
        />
        <StatCard
          icon={XCircle}
          label={t("platformSummary.observability.problems")}
          value={String(summary.problems.length)}
          sub={
            summary.problemRate === null
              ? t("platformSummary.observability.noRate")
              : t("platformSummary.observability.problemRate", { rate: (summary.problemRate * 100).toFixed(1) })
          }
          accent={summary.problems.length > 0 ? "rose" : "slate"}
        />
        <StatCard
          icon={Timer}
          label={t("platformSummary.observability.duration")}
          value={summary.medianSeconds === null ? "—" : formatDuration(summary.medianSeconds)}
          sub={
            summary.slowSeconds === null
              ? undefined
              : t("platformSummary.observability.slow", { time: formatDuration(summary.slowSeconds) })
          }
          accent="violet"
        />
        <StatCard
          icon={Coins}
          label={t("platformSummary.observability.cost")}
          value={formatUsd(today)}
          sub={t("platformSummary.observability.costSub")}
          accent="amber"
        />
      </Kpis>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Panel title={t("platformSummary.observability.roles")}>
          {summary.roles.length === 0 ? (
            <Empty>{t("platformSummary.observability.rolesNone")}</Empty>
          ) : (
            <ul className="space-y-2">
              {summary.roles.map((role) => (
                <li
                  key={role.role}
                  className="grid grid-cols-[minmax(0,15rem)_minmax(0,1fr)_2.5rem] items-center gap-3 text-[12.5px]"
                >
                  <span className="min-w-0 truncate" title={role.role}>
                    <span className="text-foreground">{roleLabel(role.role)}</span>
                    {roleLabel(role.role) !== role.role && (
                      <span className="text-muted-foreground ml-1.5 font-mono text-[11px]">{role.role}</span>
                    )}
                  </span>
                  <span className="bg-muted h-2 overflow-hidden rounded-full">
                    <span className="bg-series-1 block h-full" style={{ width: `${(role.count / maxRole) * 100}%` }} />
                  </span>
                  <span className="text-muted-foreground text-right font-mono">{role.count}</span>
                </li>
              ))}
            </ul>
          )}
        </Panel>
        <Panel
          title={t("platformSummary.observability.problemsPanel")}
          actions={<MoreLink link={tracesLink({ result: "failed" })} label={SHELL_LABELS.traces} />}
        >
          {summary.problems.length === 0 && quotaWaits.length === 0 ? (
            <Empty>{t("platformSummary.observability.noProblems")}</Empty>
          ) : (
            <ul className="divide-border divide-y">
              {summary.problems.slice(0, 6).map((trace) => (
                <li key={trace.id} className="flex items-center gap-2 py-2 text-[12.5px]">
                  <span className={`shrink-0 rounded-md px-1.5 py-0.5 text-[11px] ${RESULT_STYLE[trace.result]}`}>
                    {t(`traces.result.${trace.result}`)}
                  </span>
                  <Link
                    {...traceLink(trace.book_id, trace.id)}
                    className="text-foreground min-w-0 flex-1 truncate hover:underline"
                  >
                    {traceName(trace)}
                  </Link>
                  <span className="text-muted-foreground shrink-0 truncate text-[12px]">{trace.book_name}</span>
                </li>
              ))}
              {quotaWaits.map(({ row, wait }) => (
                <li key={`${row.book_id}-wait`} className="flex items-center gap-2 py-2 text-[12.5px]">
                  <span className="bg-warning/10 text-warning shrink-0 rounded-md px-1.5 py-0.5 text-[11px]">
                    {t("platformSummary.observability.waiting")}
                  </span>
                  <span className="text-foreground min-w-0 flex-1 truncate">
                    {wait.until
                      ? `${t(`vocab.wait.${wait.kind}`)} ${t("platformSummary.observability.waitUntil", { time: formatClock(wait.until) })}`
                      : t(`vocab.wait.${wait.kind}`)}
                  </span>
                  <Link
                    {...bookLink(row.book_id)}
                    className="text-muted-foreground shrink-0 truncate text-[12px] hover:underline"
                  >
                    {row.title}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
      <Panel
        title={t("platformSummary.observability.recent")}
        actions={<MoreLink link={tracesLink()} label={SHELL_LABELS.traces} />}
        bodyClassName="overflow-x-auto p-0"
      >
        {items.length === 0 ? (
          <div className="p-4">
            <Empty>{t("platformSummary.observability.noRecent")}</Empty>
          </div>
        ) : (
          <table className="w-full min-w-[640px] text-[12.5px]">
            <thead className="text-muted-foreground text-[11.5px]">
              <tr className="border-border border-b">
                {(["result", "work", "book", "time", "spans", "start"] as const).map((key) => (
                  <th key={key} className={`px-4 py-2 font-medium ${key === "start" ? "text-right" : "text-left"}`}>
                    {t(`platformSummary.observability.columns.${key}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.slice(0, 8).map((trace) => (
                <tr key={trace.id} className="border-border border-b last:border-0">
                  <td className="px-4 py-2">
                    <span className={`rounded-md px-1.5 py-0.5 text-[11px] ${RESULT_STYLE[trace.result]}`}>
                      {t(`traces.result.${trace.result}`)}
                    </span>
                  </td>
                  <td className="px-4">
                    <Link {...traceLink(trace.book_id, trace.id)} className="text-foreground hover:underline">
                      {traceName(trace)}
                    </Link>
                  </td>
                  <td className="text-muted-foreground px-4">{trace.book_name}</td>
                  <td className="px-4 font-mono">
                    {trace.end_time
                      ? formatDuration((Date.parse(trace.end_time) - Date.parse(trace.start_time)) / 1000)
                      : "—"}
                  </td>
                  <td className="px-4 font-mono">{trace.span_count}</td>
                  <td className="text-muted-foreground px-4 text-right font-mono">{formatClock(trace.start_time)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </>
  );
}

function GenerationSummary() {
  const { t } = useTranslation();
  const now = useNowSnapshot();
  const { data: board } = useStatus();
  const { data: books } = useBooks();
  const bookIds = useMemo(() => (books ?? []).map((summary) => summary.book.id), [books]);
  const { runs } = useLibraryRuns(bookIds);
  const rows = board?.items ?? [];
  const status = statusSummary(rows);
  const today = generationSummary(runs, now);

  return (
    <>
      <Kpis>
        <StatCard
          icon={Loader}
          label={t("platformSummary.generation.running")}
          value={`${status.running} / ${status.total}`}
          sub={t("platformSummary.generation.runningSub", { total: status.total })}
          accent="cyan"
        />
        <StatCard
          icon={PauseCircle}
          label={t("platformSummary.generation.setAside")}
          value={String(status.setAside)}
          sub={t("platformSummary.generation.setAsideSub")}
          accent={status.setAside > 0 ? "rose" : "slate"}
        />
        <StatCard
          icon={Activity}
          label={t("platformSummary.generation.today")}
          value={String(today.today)}
          sub={t("platformSummary.generation.todaySub", { count: today.failedToday })}
          accent="violet"
        />
        <StatCard
          icon={UserRound}
          label={t("platformSummary.generation.yourTurn")}
          value={String(status.yourTurn.length)}
          sub={t("platformSummary.generation.yourTurnSub")}
          accent={status.yourTurn.length > 0 ? "amber" : "slate"}
        />
      </Kpis>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Panel
          title={t("platformSummary.generation.activePanel")}
          actions={<MoreLink link={statusLink()} label={SHELL_LABELS.status} />}
        >
          {status.active.length === 0 ? (
            <Empty>{t("platformSummary.generation.noActive")}</Empty>
          ) : (
            <ul className="divide-border divide-y">
              {status.active.map((row) => (
                <ActiveRow key={row.book_id} row={row} />
              ))}
            </ul>
          )}
        </Panel>
        <Panel title={t("platformSummary.generation.graphsPanel")}>
          {today.byGraph.length === 0 ? (
            <Empty>{t("platformSummary.generation.noRuns")}</Empty>
          ) : (
            <ul className="divide-border divide-y">
              {today.byGraph.map((item) => (
                <li key={item.graph} className="flex items-center justify-between py-2 text-[12.5px]">
                  <span className="text-foreground">{graphName(item.graph, item.graph)}</span>
                  <span className="text-muted-foreground font-mono">{item.count}</span>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </>
  );
}

function ActiveRow({ row }: { row: BookStatusRow }) {
  const { t } = useTranslation();
  return (
    <li className="flex items-center gap-2 py-2 text-[12.5px]">
      <BookOpen aria-hidden="true" size={14} className="text-muted-foreground shrink-0" />
      <Link {...bookLink(row.book_id)} className="text-foreground min-w-0 truncate font-medium hover:underline">
        {row.title}
      </Link>
      {row.phase && (
        <span className="bg-primary/10 text-primary shrink-0 rounded px-1.5 text-[11px]">
          {graphName(row.phase, row.phase_label)}
        </span>
      )}
      <span className="text-muted-foreground min-w-0 flex-1 truncate text-right text-[12px]">
        {row.alive ? placeText(row.place) : t("home.wantedStopped")}
      </span>
    </li>
  );
}

function EvaluationSummary() {
  const { t } = useTranslation();
  const { data: books } = useBooks();
  const bookIds = useMemo(() => (books ?? []).map((summary) => summary.book.id), [books]);
  const { trends } = useScoreTrends(bookIds);
  const rows = (books ?? []).map((summary) => ({
    book: summary.book,
    row: scoreRow(trends.get(summary.book.id) ?? []),
  }));
  const scored = rows.filter((item) => item.row);
  const means = scored.map((item) => item.row?.latest.mean_score).filter((value): value is number => value != null);
  const mean = means.length > 0 ? means.reduce((sum, value) => sum + value, 0) / means.length : null;

  return (
    <>
      <Kpis>
        <StatCard
          icon={ClipboardCheck}
          label={t("platformSummary.evaluation.scored")}
          value={String(scored.length)}
          sub={t("platformSummary.evaluation.scoredSub", { total: rows.length })}
          accent="cyan"
        />
        <StatCard
          icon={Activity}
          label={t("platformSummary.evaluation.mean")}
          value={mean === null ? "—" : mean.toFixed(2)}
          sub={t("platformSummary.evaluation.meanSub")}
          accent="lime"
        />
      </Kpis>
      <Panel title={t("platformSummary.evaluation.trendPanel")} bodyClassName="overflow-x-auto p-0">
        {scored.length === 0 ? (
          <div className="p-4">
            <Empty>{t("platformSummary.evaluation.noScores")}</Empty>
          </div>
        ) : (
          <table className="w-full min-w-[640px] text-[12.5px]">
            <thead className="text-muted-foreground text-[11.5px]">
              <tr className="border-border border-b">
                {(["book", "score", "change", "passed", "count", "at"] as const).map((key) => (
                  <th key={key} className="px-4 py-2 text-left font-medium">
                    {t(`platformSummary.evaluation.columns.${key}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {scored.map(({ book, row }) =>
                row ? (
                  <tr key={book.id} className="border-border border-b last:border-0">
                    <td className="px-4 py-2">
                      <Link {...scoresLink(book.id)} className="text-foreground hover:underline">
                        {book.name}
                      </Link>
                    </td>
                    <td className="px-4 font-mono">
                      {row.latest.mean_score?.toFixed(2) ?? t("platformSummary.evaluation.noScore")}
                    </td>
                    <td
                      className={`px-4 font-mono ${row.delta === null ? "text-muted-foreground" : row.delta >= 0 ? "text-success" : "text-destructive"}`}
                    >
                      {row.delta === null ? "—" : `${row.delta >= 0 ? "+" : ""}${row.delta.toFixed(2)}`}
                    </td>
                    <td className="px-4 font-mono">
                      {row.latest.passed} / {row.latest.scored}
                    </td>
                    <td className="px-4 font-mono">{row.points.length}</td>
                    <td className="text-muted-foreground px-4">{formatDateTime(row.latest.finished_at)}</td>
                  </tr>
                ) : null,
              )}
            </tbody>
          </table>
        )}
      </Panel>
    </>
  );
}

function PublishCell({ item }: { item: StatusPublish | undefined }) {
  const { t } = useTranslation();
  if (!item?.deployed_at) return <span className="text-muted-foreground">{t("status.notDeployed")}</span>;
  return (
    <span>
      <span className="text-foreground font-mono">{item.book_version?.slice(0, 7)}</span>{" "}
      <span className="text-muted-foreground">{formatDateTime(item.deployed_at)}</span>
      {item.changes_since ? (
        <span className="text-warning block text-[11.5px]">
          {t("bookConsole.changesSince", { count: item.changes_since })}
        </span>
      ) : null}
    </span>
  );
}

function DeliverySummary() {
  const { t } = useTranslation();
  const { data: board } = useStatus();
  const rows = board?.items ?? [];
  const delivery = deliverySummary(rows);
  return (
    <>
      <Kpis>
        <StatCard
          icon={Rocket}
          label={t("platformSummary.delivery.published")}
          value={String(delivery.published)}
          sub={t("platformSummary.delivery.publishedSub", { total: rows.length })}
          accent="lime"
        />
        <StatCard
          icon={Hourglass}
          label={t("platformSummary.delivery.withChanges")}
          value={String(delivery.withChanges)}
          sub={t("platformSummary.delivery.withChangesSub")}
          accent={delivery.withChanges > 0 ? "amber" : "slate"}
        />
        <StatCard
          icon={ShieldAlert}
          label={t("platformSummary.delivery.backupBehind")}
          value={String(delivery.backupBehind)}
          sub={t("platformSummary.delivery.backupBehindSub")}
          accent={delivery.backupBehind > 0 ? "rose" : "slate"}
        />
      </Kpis>
      <Panel title={t("platformSummary.delivery.booksPanel")} bodyClassName="overflow-x-auto p-0">
        <table className="w-full min-w-[640px] text-[12.5px]">
          <thead className="text-muted-foreground text-[11.5px]">
            <tr className="border-border border-b">
              {(["book", "production", "preview", "backup"] as const).map((key) => (
                <th key={key} className="px-4 py-2 text-left font-medium">
                  {t(`platformSummary.delivery.columns.${key}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.book_id} className="border-border border-b align-top last:border-0">
                <td className="px-4 py-2">
                  <Link {...releasesLink(row.book_id)} className="text-foreground hover:underline">
                    {row.title}
                  </Link>
                </td>
                <td className="px-4 py-2">
                  <PublishCell item={row.publish.find((item) => item.target === "production")} />
                </td>
                <td className="px-4 py-2">
                  <PublishCell item={row.publish.find((item) => item.target === "preview")} />
                </td>
                <td className="text-muted-foreground px-4 py-2">{backupText(row.backup)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
    </>
  );
}
