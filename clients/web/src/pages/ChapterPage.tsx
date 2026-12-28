import { chapterStatusName, noteText, revisionSourceName, revisionStatusName } from "../i18n/vocab";
import { useTranslation } from "react-i18next";
import { Link } from "@tanstack/react-router";
import { FileText, ListChecks, Wrench } from "lucide-react";
import { useChapter } from "../api/hooks";
import type { ChapterDetail, ChapterItem, ChapterRound, RoundReview } from "../api/models";
import { EmptyState } from "../components/ui/EmptyState";
import {
  CHAPTER_TABS,
  CHAPTER_TAB_LABELS,
  type ChapterTab,
  chapterLink,
  revisionsLink,
  siteHref,
  tracesLink,
} from "../lib/router";

const TAB_ICONS: Record<ChapterTab, typeof FileText> = {
  draft: FileText,
  rounds: ListChecks,
  revisions: Wrench,
};

const STATUS_STYLE: Record<ChapterItem["status"], string> = {
  passed: "bg-success/10 text-success",
  needs_human: "bg-warning/10 text-warning",
  todo: "bg-muted text-foreground",
};

/**
 * 章 1 つのページ（詳細の型。#359、ADR 0056）。見出しに今の様子、タブで原稿・試行と判定・修正項目。
 * 実行をまたいで章の記録を集めて見せる。トレースのタブは本 1 冊のトレース（#349）で足す。
 */
export function ChapterPage({ bookId, chapterId, tab }: { bookId: string; chapterId: string; tab: ChapterTab }) {
  const { t } = useTranslation();
  const { data: detail, error } = useChapter(bookId, chapterId);
  if (!detail) {
    // 読み込み中と読めないときも、ページの見出しは章の ID にする
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <h1 className="text-foreground font-mono text-xl font-semibold">{chapterId}</h1>
        {error ? (
          <EmptyState title={t("chapter.failed")}>{error}</EmptyState>
        ) : (
          <div className="text-muted-foreground text-[13px]">{t("common.loading")}</div>
        )}
      </div>
    );
  }
  const { chapter } = detail;
  return (
    <div className="mx-auto max-w-5xl">
      <header className="mb-4 space-y-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-muted-foreground font-mono text-[12px]">{chapter.id}</span>
          <span className={`rounded-md px-1.5 py-0.5 text-[11px] ${STATUS_STYLE[chapter.status]}`}>
            {chapterStatusName(chapter.status, chapter.waiting_for)}
          </span>
          <span className="text-muted-foreground text-[12px]">
            {t("chapter.attempts", { count: chapter.attempts })}
          </span>
          <Link
            {...tracesLink({ book: bookId, chapter: chapter.id })}
            className="text-primary ml-auto text-[12.5px] hover:underline"
          >
            {t("chapter.traces")}
          </Link>
        </div>
        <h1 className="text-foreground text-xl font-semibold">{chapter.title || chapter.id}</h1>
        {chapter.note && (
          <p className="text-foreground text-[13px]">{t("chapter.note", { note: noteText(chapter) })}</p>
        )}
        {chapter.waiting_for.length > 0 && (
          <p className="text-warning text-[12.5px]">
            {t("chapter.waitingFor", { assets: chapter.waiting_for.join(t("chapter.assetSeparator")) })}
          </p>
        )}
      </header>
      <nav aria-label={t("chapter.tabs")} className="border-border mb-4 flex gap-1 border-b text-[13px]">
        {CHAPTER_TABS.map((key) => {
          const Icon = TAB_ICONS[key];
          const active = key === tab;
          return (
            <Link
              key={key}
              {...chapterLink(bookId, chapterId, key)}
              aria-current={active ? "page" : undefined}
              className={`-mb-px flex items-center gap-1.5 border-b-2 px-3 py-2 transition-colors ${
                active
                  ? "border-primary text-primary"
                  : "text-muted-foreground hover:border-border hover:text-foreground border-transparent"
              }`}
            >
              <Icon size={15} className="shrink-0" />
              {CHAPTER_TAB_LABELS[key]}
              {key === "rounds" && <span className="text-muted-foreground text-[11px]">{detail.rounds.length}</span>}
              {key === "revisions" && (
                <span className="text-muted-foreground text-[11px]">{detail.revisions.length}</span>
              )}
            </Link>
          );
        })}
      </nav>
      {tab === "draft" && <DraftTab bookId={bookId} chapter={chapter} />}
      {tab === "rounds" && <ChapterRounds rounds={detail.rounds} />}
      {tab === "revisions" && <RevisionsTab bookId={bookId} detail={detail} />}
    </div>
  );
}

function DraftTab({ bookId, chapter }: { bookId: string; chapter: ChapterItem }) {
  const { t } = useTranslation();
  if (!chapter.page) {
    return <EmptyState title={t("chapter.noPage")}>{t("chapter.noPageHint")}</EmptyState>;
  }
  const href = siteHref(bookId, `chapters/${chapter.id}.html`);
  return (
    <div className="space-y-2">
      <a href={href} target="_blank" rel="noreferrer" className="text-primary text-[12.5px] hover:underline">
        {t("chapter.openInTab")}
      </a>
      <iframe
        title={t("chapter.draftTitle", { title: chapter.title || chapter.id })}
        src={href}
        // 図とコードの Worker は同じ送り元でないと動かない。動かせるスクリプトと通信先は、
        // サーバーが本のページに付ける CSP で道具のファイルだけにしている（ADR 0123）
        sandbox="allow-scripts allow-same-origin allow-popups"
        className="border-border bg-card h-[70vh] w-full rounded-lg border"
      />
    </div>
  );
}

export function ChapterRounds({ rounds }: { rounds: ChapterRound[] }) {
  const { t } = useTranslation();
  if (rounds.length === 0) {
    return <EmptyState title={t("chapter.noRounds")}>{t("chapter.noRoundsHint")}</EmptyState>;
  }
  return (
    <div className="space-y-3">
      {rounds.map((round) => {
        const name = t("chapter.round", { attempt: round.attempt, round: round.round });
        return (
          <section
            key={`${round.attempt}-${round.round}`}
            aria-label={name}
            className="border-border bg-muted space-y-2 rounded-lg border p-3"
          >
            <h2 className="text-foreground text-[13.5px] font-semibold">{name}</h2>
            {round.writer_summary && <p className="text-foreground text-[13px]">{round.writer_summary}</p>}
            <ReviewResult name={t("verdict.content")} review={round.content} />
            <ReviewResult name={t("verdict.citations")} review={round.citations} />
            {round.verify && <ReviewResult name={t("verdict.verify")} review={round.verify} />}
          </section>
        );
      })}
    </div>
  );
}

function ReviewResult({ name, review }: { name: string; review: RoundReview | null }) {
  const { t } = useTranslation();
  const verdict =
    review === null ? t("chapter.notYet") : review.passed ? t("verdict.passed") : t("verdict.failed", { findings: "" });
  const color = review === null ? "text-muted-foreground" : review.passed ? "text-success" : "text-destructive";
  return (
    <div className="text-[12.5px]">
      <p className={color}>{t("verdict.reviewer", { reviewer: name, result: verdict })}</p>
      {review?.summary && <p className="text-muted-foreground">{review.summary}</p>}
      {review && review.errors.length > 0 && (
        <ul className="text-foreground mt-1 list-disc space-y-0.5 pl-5">
          {review.errors.map((finding, index) => (
            <li key={index}>
              <span className="text-muted-foreground font-mono text-[11.5px]">{finding.location}</span>{" "}
              {finding.problem}
              {finding.fix && <span className="text-muted-foreground">{t("chapter.fix", { fix: finding.fix })}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function RevisionsTab({ bookId, detail }: { bookId: string; detail: ChapterDetail }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-3">
      {detail.revisions.length === 0 ? (
        <EmptyState title={t("chapter.noRevisions")}>{t("chapter.noRevisionsHint")}</EmptyState>
      ) : (
        <ul className="divide-border border-border divide-y rounded-lg border">
          {detail.revisions.map((revision) => (
            <li key={revision.id} className="space-y-0.5 px-3 py-2 text-[12.5px]">
              <div className="flex flex-wrap items-center gap-2">
                <span className="bg-muted text-foreground rounded-md px-1.5 py-0.5 text-[11px]">
                  {revisionStatusName(revision.status)}
                </span>
                <span className="text-muted-foreground">{revisionSourceName(revision.source)}</span>
                {revision.location && (
                  <span className="text-muted-foreground font-mono text-[11.5px]">{revision.location}</span>
                )}
              </div>
              <p className="text-foreground">{revision.problem}</p>
              {revision.request && <p className="text-muted-foreground">{revision.request}</p>}
            </li>
          ))}
        </ul>
      )}
      <Link {...revisionsLink(bookId)} className="text-primary inline-block text-[12.5px] hover:underline">
        {t("chapter.decide")}
      </Link>
    </div>
  );
}
