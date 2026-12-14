import { describe, expect, it } from "vitest";
import type { BookSummary, StatusPublish, RunListItem } from "../api/models";
import type { OverviewPhase } from "./bookOverview";
import {
  bookCost,
  chapterBreakdown,
  chapterHighlights,
  firstPassRate,
  phaseStripState,
  publishedFacts,
} from "./bookConsole";

type Chapter = NonNullable<BookSummary["writing"]>["chapters"][number];

const chapter = (id: string, status: Chapter["status"], attempts: number): Chapter => ({
  id,
  title: id,
  status,
  status_label: status,
  attempts,
  note: "",
  note_code: null,
  note_values: {},
  page: false,
  part_id: "p1",
  waiting_for: [],
});

const phase = (id: OverviewPhase["id"], state: OverviewPhase["state"]): OverviewPhase => ({
  id,
  state,
  title: id,
  summary: "",
  action: "",
});

describe("chapterBreakdown", () => {
  it("合格・脇に置いた・書いている（試行あり）・これから に分ける", () => {
    const chapters = [
      chapter("a", "passed", 1),
      chapter("b", "passed", 2),
      chapter("c", "needs_human", 3),
      chapter("d", "todo", 1),
      chapter("e", "todo", 0),
      chapter("f", "todo", 0),
    ];
    expect(chapterBreakdown(chapters)).toEqual({ total: 6, passed: 2, setAside: 1, writing: 1, todo: 2 });
  });
});

describe("firstPassRate", () => {
  it("合格した章のうち 1 回で通った割合と、合格までの平均の試行", () => {
    const chapters = [
      chapter("a", "passed", 1),
      chapter("b", "passed", 1),
      chapter("c", "passed", 2),
      chapter("d", "todo", 0),
    ];
    const rate = firstPassRate(chapters);
    expect(rate?.rate).toBeCloseTo(2 / 3);
    expect(rate?.meanAttempts).toBeCloseTo(4 / 3);
  });

  it("合格した章がなければ null", () => {
    expect(firstPassRate([chapter("a", "todo", 2)])).toBeNull();
  });
});

describe("chapterHighlights", () => {
  it("これからの章は、ほかで埋まらないときだけ後ろに並べる", () => {
    const chapters = [chapter("t1", "todo", 0), chapter("t2", "todo", 0)];
    expect(chapterHighlights(chapters, 4).map((item) => item.kind)).toEqual(["todo", "todo"]);
  });

  it("脇に置いた章、書いている章、最近合格した章の順に、上限まで", () => {
    const chapters = [
      chapter("p1", "passed", 1),
      chapter("p2", "passed", 1),
      chapter("w1", "todo", 1),
      chapter("s1", "needs_human", 3),
      chapter("t1", "todo", 0),
    ];
    expect(chapterHighlights(chapters, 4).map((item) => [item.chapter.id, item.kind])).toEqual([
      ["s1", "setAside"],
      ["w1", "writing"],
      ["p2", "passed"],
      ["p1", "passed"],
    ]);
  });
});

describe("phaseStripState", () => {
  it("今ここの実行には章の進みを、修正にはあなたの番の数を添える", () => {
    const counts = { passed: 11, todo: 7, needs_human: 0 };
    expect(phaseStripState(phase("write", "now"), { counts, total: 18, revisionsYours: 0 })).toEqual({
      tone: "now",
      key: "now",
      progress: { passed: 11, total: 18 },
    });
    expect(phaseStripState(phase("revise", "next"), { counts, total: 18, revisionsYours: 2 })).toEqual({
      tone: "yours",
      key: "revisionsYours",
      count: 2,
    });
    expect(phaseStripState(phase("plan", "done"), { counts, total: 18, revisionsYours: 0 })).toEqual({
      tone: "done",
      key: "done",
    });
  });
});

describe("bookCost", () => {
  const run = (started_at: string, cost_usd: number): RunListItem =>
    ({ run_id: started_at, started_at, totals: { cost_usd } }) as unknown as RunListItem;

  it("全部の実行の費用、今月の費用、合格した章 1 つあたり", () => {
    const now = new Date(2026, 11, 14, 12);
    const runs = [run(new Date(2026, 10, 30, 9).toISOString(), 4), run(new Date(2026, 11, 2, 9).toISOString(), 2)];
    expect(bookCost(runs, now, 3)).toEqual({ total: 6, month: 2, perChapter: 2 });
    expect(bookCost(runs, now, 0)).toEqual({ total: 6, month: 2, perChapter: null });
  });
});

describe("publishedFacts", () => {
  const facts = (target: StatusPublish["target"], patch: Partial<StatusPublish>): StatusPublish => ({
    target,
    label: target,
    book_version: null,
    changes_since: null,
    deployed_at: null,
    ...patch,
  });

  it("公開を先に、出したことのあるものだけ", () => {
    const list = [
      facts("preview", { book_version: "abc", deployed_at: "2026-12-10T00:00:00Z", changes_since: 0 }),
      facts("production", { book_version: "def", deployed_at: "2026-12-09T00:00:00Z", changes_since: 5 }),
    ];
    expect(publishedFacts(list).map((item) => item.target)).toEqual(["production", "preview"]);
    expect(publishedFacts([facts("production", {})])).toEqual([]);
  });
});
