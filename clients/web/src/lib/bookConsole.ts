import type { BookSummary, DailyUsage, StatusPublish } from "../api/models";
import type { OverviewPhase } from "./bookOverview";
import { monthCost, totalCost } from "./usage";

/**
 * 本の Overview（#513、ADR 0101）の数字と欄を、本の状態から決める。画面は並べて描くだけ。
 * 5 つのフェーズの状態そのものは lib/bookOverview.ts（#358）が決め、ここは 1 行の帯と数字の欄に読み替える。
 */

type Chapter = NonNullable<BookSummary["writing"]>["chapters"][number];
type ChapterCounts = NonNullable<BookSummary["writing"]>["counts"];

export interface ChapterBreakdown {
  total: number;
  passed: number;
  /** 上限まで不合格で、人の判断を待っている */
  setAside: number;
  /** まだ合格していないが、1 回は試した */
  writing: number;
  /** まだ 1 回も試していない */
  todo: number;
}

export function chapterBreakdown(chapters: Chapter[]): ChapterBreakdown {
  const breakdown = { total: chapters.length, passed: 0, setAside: 0, writing: 0, todo: 0 };
  for (const item of chapters) {
    if (item.status === "passed") breakdown.passed += 1;
    else if (item.status === "needs_human") breakdown.setAside += 1;
    else if (item.attempts > 0) breakdown.writing += 1;
    else breakdown.todo += 1;
  }
  return breakdown;
}

export interface FirstPassRate {
  /** 合格した章のうち、1 回めの試行で通った割合（0〜1） */
  rate: number;
  /** 合格した章の、合格までの平均の試行の数 */
  meanAttempts: number;
}

export function firstPassRate(chapters: Chapter[]): FirstPassRate | null {
  const passed = chapters.filter((item) => item.status === "passed");
  if (passed.length === 0) return null;
  const first = passed.filter((item) => item.attempts <= 1).length;
  const attempts = passed.reduce((sum, item) => sum + Math.max(item.attempts, 1), 0);
  return { rate: first / passed.length, meanAttempts: attempts / passed.length };
}

export type HighlightKind = "setAside" | "writing" | "passed" | "todo";

export interface ChapterHighlight {
  chapter: Chapter;
  kind: HighlightKind;
}

/** 章の様子の欄：気にかけたい順（脇に置いた → 書いている → 最近合格した → これから）に、上限まで */
export function chapterHighlights(chapters: Chapter[], limit: number): ChapterHighlight[] {
  const setAside = chapters.filter((item) => item.status === "needs_human");
  const writing = chapters.filter((item) => item.status === "todo" && item.attempts > 0);
  // 章の記録に合格の時刻はないので、目次で後ろの章ほど最近合格したとみなす
  const passed = chapters.filter((item) => item.status === "passed").reverse();
  const todo = chapters.filter((item) => item.status === "todo" && item.attempts === 0);
  return [
    ...setAside.map((item) => ({ chapter: item, kind: "setAside" as const })),
    ...writing.map((item) => ({ chapter: item, kind: "writing" as const })),
    ...passed.map((item) => ({ chapter: item, kind: "passed" as const })),
    ...todo.map((item) => ({ chapter: item, kind: "todo" as const })),
  ].slice(0, limit);
}

export type StripTone = "done" | "now" | "yours" | "next" | "later";

export type StripState =
  | { tone: StripTone; key: "done" | "yours" | "next" | "later" }
  | { tone: "now"; key: "now"; progress?: { passed: number; total: number } }
  | { tone: "yours"; key: "revisionsYours"; count: number };

/** 帯の 1 つのフェーズの短い言葉（済み／今ここ・11/18 章／2 件あなたの番 など） */
export function phaseStripState(
  phase: OverviewPhase,
  context: { counts: ChapterCounts | null; total: number; revisionsYours: number },
): StripState {
  if (phase.id === "revise" && context.revisionsYours > 0)
    return { tone: "yours", key: "revisionsYours", count: context.revisionsYours };
  if (phase.state === "now") {
    if (phase.id === "write" && context.counts && context.total > 0)
      return { tone: "now", key: "now", progress: { passed: context.counts.passed, total: context.total } };
    return { tone: "now", key: "now" };
  }
  return { tone: phase.state, key: phase.state } as StripState;
}

export interface BookCost {
  total: number;
  month: number;
  /** 合格した章 1 つあたり（合格がなければ null） */
  perChapter: number | null;
}

/** この本の費用（#541）：本と日ごとの費用（1 年分）をこの本で絞って足す */
export function bookCost(usage: DailyUsage[], bookId: string, now: Date, passedChapters: number): BookCost {
  const total = totalCost(usage, bookId);
  return {
    total,
    month: monthCost(usage, now, bookId),
    perChapter: passedChapters > 0 ? total / passedChapters : null,
  };
}

/** 配布の欄：出したことのある先だけを、公開 → テスト公開の順に */
export function publishedFacts(publish: StatusPublish[]): StatusPublish[] {
  const order: Record<StatusPublish["target"], number> = { production: 0, preview: 1 };
  return publish.filter((item) => item.deployed_at).sort((left, right) => order[left.target] - order[right.target]);
}
