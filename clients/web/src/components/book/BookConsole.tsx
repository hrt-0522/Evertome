import { useTranslation } from "react-i18next";
import { Link } from "@tanstack/react-router";
import { ArrowRight, BookOpen, ChevronRight, ClipboardCheck, Coins, Repeat, Rocket, UserRound } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import type { BookSummary, StatusPublish } from "../../api/models";
import { noteText, publishTargetName } from "../../i18n/vocab";
import {
  type BookCost,
  type ChapterBreakdown,
  type ChapterHighlight,
  type FirstPassRate,
  type StripTone,
  phaseStripState,
} from "../../lib/bookConsole";
import type { OverviewPhase } from "../../lib/bookOverview";
import { formatDateTime, formatUsd } from "../../lib/format";
import { type PageLink, chapterLink } from "../../lib/router";
import { Pill } from "../ui/StatusBadge";
import { Panel } from "../ui/Panel";

/**
 * 本の Overview の部品（#513、ADR 0101。イメージは 2026-12-14 に本人が承認した 2-book-overview-beige.png）：
 * 1 行のフェーズの帯・数字の欄・章の様子・配布。決め方は lib/bookConsole.ts で、ここは描くだけ。
 */

const TONE_TEXT: Record<StripTone, string> = {
  done: "text-success",
  now: "text-primary",
  yours: "text-warning",
  next: "text-foreground",
  later: "text-muted-foreground",
};

/** 5 つのフェーズを横 1 行に（状態は色と文字の両方で。修正は終わらないので、帯の右に「続けて回る」） */
export function PhaseStrip({
  phases,
  writing,
  revisionsYours,
}: {
  phases: OverviewPhase[];
  writing: BookSummary["writing"];
  revisionsYours: number;
}) {
  const { t } = useTranslation();
  const context = { counts: writing?.counts ?? null, total: writing?.chapters.length ?? 0, revisionsYours };
  return (
    <div className="glass flex flex-wrap items-center gap-x-2 gap-y-3 rounded-2xl px-4 py-3">
      <ol aria-label={t("loop.phases")} className="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-3">
        {phases.map((phase, index) => {
          const state = phaseStripState(phase, context);
          const text =
            state.key === "revisionsYours"
              ? t("bookConsole.strip.revisionsYours", { count: state.count })
              : state.key === "now" && state.progress
                ? t("bookConsole.strip.progress", state.progress)
                : t(`loop.state.${state.key}`);
          const body = (
            <>
              <span className="text-muted-foreground font-mono text-[12px]">{index + 1}</span>
              <span className="min-w-0">
                <span className="text-foreground block text-[13.5px] font-semibold">{phase.title}</span>
                <span className={`block text-[12px] ${TONE_TEXT[state.tone]}`}>{text}</span>
              </span>
            </>
          );
          return (
            <li
              key={phase.id}
              data-phase={phase.id}
              data-state={phase.state}
              aria-current={phase.state === "now" ? "step" : undefined}
              className="flex min-w-[8.5rem] flex-1 items-center gap-2"
            >
              {phase.link ? (
                <Link {...phase.link} className="hover:bg-muted flex items-center gap-2 rounded-lg px-2 py-1">
                  {body}
                </Link>
              ) : (
                <span className="flex items-center gap-2 px-2 py-1">{body}</span>
              )}
              {index < phases.length - 1 && (
                <ChevronRight aria-hidden="true" size={14} className="text-muted-foreground ml-auto shrink-0" />
              )}
            </li>
          );
        })}
      </ol>
      <span className="text-muted-foreground flex items-center gap-1.5 text-[12px]">
        <Repeat aria-hidden="true" size={13} />
        {t("bookConsole.strip.keepsGoing")}
      </span>
    </div>
  );
}

function KpiCard({
  icon: Icon,
  label,
  tone = "default",
  children,
}: {
  icon: LucideIcon;
  label: string;
  tone?: "default" | "warning";
  children: ReactNode;
}) {
  const warning = tone === "warning";
  return (
    <div className={`glass rounded-2xl px-4 py-3 ${warning ? "ring-warning/40 ring-1" : ""}`}>
      <div className={`flex items-center gap-1.5 text-[12px] ${warning ? "text-warning" : "text-muted-foreground"}`}>
        <Icon aria-hidden="true" size={14} />
        <span>{label}</span>
      </div>
      {children}
    </div>
  );
}

const VALUE = "text-foreground mt-1 font-mono text-2xl leading-tight font-semibold tabular-nums";
const SUB = "text-muted-foreground mt-1 text-[11.5px]";

/** 数字の欄：章（合格／全部と内訳の帯）・あなたの番・初回合格率・この本の費用 */
export function BookKpis({
  breakdown,
  yourTurn,
  firstYourTurn,
  firstPass,
  cost,
}: {
  breakdown: ChapterBreakdown;
  yourTurn: number;
  firstYourTurn: string | null;
  firstPass: FirstPassRate | null;
  cost: BookCost;
}) {
  const { t } = useTranslation();
  const parts = [
    { key: "passed", count: breakdown.passed, color: "bg-success" },
    { key: "setAside", count: breakdown.setAside, color: "bg-destructive" },
    { key: "writing", count: breakdown.writing, color: "bg-primary" },
  ];
  return (
    <section aria-label={t("bookConsole.kpis")} className="grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] gap-3">
      <KpiCard icon={BookOpen} label={t("bookConsole.chapters")}>
        {breakdown.total > 0 ? (
          <>
            <div className={VALUE}>{t("bookConsole.chaptersValue", { ...breakdown })}</div>
            <div
              role="img"
              aria-label={t("bookConsole.chaptersBar")}
              className="bg-muted mt-2 flex h-1.5 overflow-hidden rounded-full"
            >
              {parts.map((part) =>
                part.count > 0 ? (
                  <span
                    key={part.key}
                    className={part.color}
                    style={{ width: `${(part.count / breakdown.total) * 100}%` }}
                  />
                ) : null,
              )}
            </div>
            <div className={SUB}>{t("bookConsole.chaptersSub", { ...breakdown })}</div>
          </>
        ) : (
          <>
            <div className={VALUE}>0</div>
            <div className={SUB}>{t("bookConsole.noChapters")}</div>
          </>
        )}
      </KpiCard>
      <KpiCard icon={UserRound} label={t("bookConsole.yourTurn")} tone={yourTurn > 0 ? "warning" : "default"}>
        <div className={`${VALUE} ${yourTurn > 0 ? "text-warning" : ""}`}>{yourTurn}</div>
        <div className={`${SUB} truncate`}>{firstYourTurn ?? t("bookConsole.yourTurnNone")}</div>
      </KpiCard>
      <KpiCard icon={ClipboardCheck} label={t("bookConsole.firstPass")}>
        <div className={VALUE}>{firstPass ? `${Math.round(firstPass.rate * 100)}%` : "—"}</div>
        <div className={SUB}>
          {firstPass
            ? t("bookConsole.firstPassSub", { attempts: firstPass.meanAttempts.toFixed(1) })
            : t("bookConsole.firstPassNone")}
        </div>
      </KpiCard>
      <KpiCard icon={Coins} label={t("bookConsole.cost")}>
        <div className={VALUE}>{formatUsd(cost.total)}</div>
        <div className={SUB}>
          {t("bookConsole.costSub", { month: formatUsd(cost.month) })}
          {cost.perChapter !== null && t("bookConsole.costPerChapter", { perChapter: formatUsd(cost.perChapter) })}
        </div>
      </KpiCard>
    </section>
  );
}

function PanelLink({ link, label }: { link: PageLink; label: string }) {
  return (
    <Link {...link} className="text-primary flex items-center gap-1 text-[12px] font-medium hover:underline">
      {label}
      <ArrowRight aria-hidden="true" size={12} />
    </Link>
  );
}

const KIND_TONE = { setAside: "rose", writing: "cyan", passed: "lime", todo: "slate" } as const;

/** 章の様子：気にかけたい章（脇に置いた → 書いている → 最近合格した）を数行 */
export function ChapterStatusPanel({
  bookId,
  rows,
  moreLink,
  moreLabel,
}: {
  bookId: string;
  rows: ChapterHighlight[];
  moreLink: PageLink;
  moreLabel: string;
}) {
  const { t } = useTranslation();
  return (
    <Panel title={t("bookConsole.chapterPanel")} actions={<PanelLink link={moreLink} label={moreLabel} />}>
      {rows.length === 0 ? (
        <p className="text-muted-foreground text-[12.5px]">{t("bookConsole.noChapterRows")}</p>
      ) : (
        <ul className="divide-border divide-y">
          {rows.map(({ chapter, kind }) => (
            <li
              key={chapter.id}
              data-chapter-row={kind}
              className="grid grid-cols-[3.5rem_minmax(0,1fr)_auto] items-center gap-3 py-2 text-[13px]"
            >
              <span className="text-muted-foreground font-mono text-[12px]">{chapter.id}</span>
              <span className="flex min-w-0 items-center gap-2">
                <Link {...chapterLink(bookId, chapter.id)} className="text-foreground truncate hover:underline">
                  {chapter.title}
                </Link>
                <Pill tone={KIND_TONE[kind]}>{t(`bookConsole.kind.${kind}`)}</Pill>
              </span>
              <span className="text-muted-foreground max-w-[22rem] truncate text-right text-[12px]">
                {noteText(chapter) ||
                  (chapter.attempts > 0 ? t("bookConsole.attempts", { count: chapter.attempts }) : "")}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

/** 配布：出しているバージョンと、出したあとの変更（出し直すかの目安）。控えの様子も添える */
export function DeliveryPanel({
  published,
  backupLabel,
  moreLink,
  moreLabel,
}: {
  published: StatusPublish[];
  backupLabel: string | null;
  moreLink: PageLink;
  moreLabel: string;
}) {
  const { t } = useTranslation();
  return (
    <Panel
      title={
        <span className="flex items-center gap-1.5">
          <Rocket aria-hidden="true" size={14} />
          {t("bookConsole.delivery")}
        </span>
      }
      actions={<PanelLink link={moreLink} label={moreLabel} />}
    >
      {published.length === 0 ? (
        <p className="text-muted-foreground text-[12.5px]">{t("bookConsole.notPublished")}</p>
      ) : (
        <ul className="divide-border divide-y">
          {published.map((item) => (
            <li key={item.target} data-published={item.target} className="space-y-1 py-2 text-[13px]">
              <div className="flex items-center gap-2">
                <Pill tone={item.target === "production" ? "lime" : "cyan"}>
                  {t("bookConsole.published", { label: publishTargetName(item.target) })}
                </Pill>
                <span className="text-foreground font-mono text-[12px]">{item.book_version?.slice(0, 7)}</span>
                <span className="text-muted-foreground ml-auto text-[12px]">
                  {t("bookConsole.deployedAt", { time: formatDateTime(item.deployed_at) })}
                </span>
              </div>
              <div className={item.changes_since ? "text-warning text-[12px]" : "text-muted-foreground text-[12px]"}>
                {item.changes_since
                  ? t("bookConsole.changesSince", { count: item.changes_since })
                  : t("bookConsole.noChanges")}
              </div>
            </li>
          ))}
        </ul>
      )}
      {backupLabel && (
        <p className="text-muted-foreground mt-2 text-[12px]">{t("bookConsole.backup", { label: backupLabel })}</p>
      )}
    </Panel>
  );
}
