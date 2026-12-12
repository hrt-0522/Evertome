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
  passed: "bg-lime-400/10 text-lime-300",
  needs_human: "bg-amber-400/10 text-amber-300",
  todo: "bg-white/5 text-slate-300",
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
        <h1 className="font-mono text-xl font-semibold text-slate-100">{chapterId}</h1>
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
          <span className="font-mono text-[12px] text-slate-400">{chapter.id}</span>
          <span className={`rounded-md px-1.5 py-0.5 text-[11px] ${STATUS_STYLE[chapter.status]}`}>
            {chapterStatusName(chapter.status, chapter.waiting_for)}
          </span>
          <span className="text-[12px] text-slate-400">{t("chapter.attempts", { count: chapter.attempts })}</span>
          <Link
            {...tracesLink({ book: bookId, chapter: chapter.id })}
            className="ml-auto text-[12.5px] text-cyan-300 hover:underline"
          >
            {t("chapter.traces")}
          </Link>
        </div>
        <h1 className="text-xl font-semibold text-slate-100">{chapter.title || chapter.id}</h1>
        {chapter.note && <p className="text-[13px] text-slate-300">{t("chapter.note", { note: noteText(chapter) })}</p>}
        {chapter.waiting_for.length > 0 && (
          <p className="text-[12.5px] text-amber-300">
            {t("chapter.waitingFor", { assets: chapter.waiting_for.join(t("chapter.assetSeparator")) })}
          </p>
        )}
      </header>
      <nav aria-label={t("chapter.tabs")} className="mb-4 flex gap-1 border-b border-white/10 text-[13px]">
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
                  ? "border-cyan-300 text-cyan-200"
                  : "border-transparent text-slate-400 hover:border-white/20 hover:text-slate-200"
              }`}
            >
              <Icon size={15} className="shrink-0" />
              {CHAPTER_TAB_LABELS[key]}
              {key === "rounds" && <span className="text-[11px] text-slate-500">{detail.rounds.length}</span>}
              {key === "revisions" && <span className="text-[11px] text-slate-500">{detail.revisions.length}</span>}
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
      <a href={href} target="_blank" rel="noreferrer" className="text-[12.5px] text-cyan-300 hover:underline">
        {t("chapter.openInTab")}
      </a>
      <iframe
        title={t("chapter.draftTitle", { title: chapter.title || chapter.id })}
        src={href}
        // 本のページは図や数式のためにスクリプトを動かすが、画面（同じオリジン）には触らせない
        sandbox="allow-scripts allow-popups"
        className="h-[70vh] w-full rounded-lg border border-white/10 bg-white"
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
            className="space-y-2 rounded-lg border border-white/10 bg-white/[0.02] p-3"
          >
            <h2 className="text-[13.5px] font-semibold text-slate-100">{name}</h2>
            {round.writer_summary && <p className="text-[13px] text-slate-300">{round.writer_summary}</p>}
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
  const color = review === null ? "text-slate-400" : review.passed ? "text-lime-300" : "text-rose-300";
  return (
    <div className="text-[12.5px]">
      <p className={color}>{t("verdict.reviewer", { reviewer: name, result: verdict })}</p>
      {review?.summary && <p className="text-slate-400">{review.summary}</p>}
      {review && review.errors.length > 0 && (
        <ul className="mt-1 list-disc space-y-0.5 pl-5 text-slate-300">
          {review.errors.map((finding, index) => (
            <li key={index}>
              <span className="font-mono text-[11.5px] text-slate-400">{finding.location}</span> {finding.problem}
              {finding.fix && <span className="text-slate-400">{t("chapter.fix", { fix: finding.fix })}</span>}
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
        <ul className="divide-y divide-white/10 rounded-lg border border-white/10">
          {detail.revisions.map((revision) => (
            <li key={revision.id} className="space-y-0.5 px-3 py-2 text-[12.5px]">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-md bg-white/5 px-1.5 py-0.5 text-[11px] text-slate-300">
                  {revisionStatusName(revision.status)}
                </span>
                <span className="text-slate-400">{revisionSourceName(revision.source)}</span>
                {revision.location && (
                  <span className="font-mono text-[11.5px] text-slate-400">{revision.location}</span>
                )}
              </div>
              <p className="text-slate-100">{revision.problem}</p>
              {revision.request && <p className="text-slate-400">{revision.request}</p>}
            </li>
          ))}
        </ul>
      )}
      <Link {...revisionsLink(bookId)} className="inline-block text-[12.5px] text-cyan-300 hover:underline">
        {t("chapter.decide")}
      </Link>
    </div>
  );
}
