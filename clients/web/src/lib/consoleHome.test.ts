import { describe, expect, it } from "vitest";
import type { BookStatusRow, RunListItem, TraceItem } from "../api/models";
import { costByDay, deliverySummary, monthCost, recentProblems, statusSummary } from "./consoleHome";

const row = (patch: Partial<BookStatusRow>): BookStatusRow => ({
  alive: false,
  backup: { state: "ok", label: "済み", error: null, last_push_at: null, unpushed: 0 },
  book_id: "b",
  desired: null,
  error: null,
  latest_run: null,
  phase: null,
  phase_label: null,
  place: null,
  publish: [],
  publish_slug: null,
  set_aside: 0,
  title: "本",
  waits: [],
  your_turn: [],
  ...patch,
});

const run = (started_at: string, cost_usd: number): RunListItem =>
  ({
    run_id: started_at,
    started_at,
    totals: {
      cost_usd,
      count: 1,
      errors: 0,
      seconds: 0,
      wait_seconds: 0,
      input_tokens: 0,
      output_tokens: 0,
      cache_read_tokens: 0,
      cache_creation_tokens: 0,
    },
  }) as unknown as RunListItem;

const trace = (result: TraceItem["result"], start_time: string): TraceItem =>
  ({
    id: start_time,
    result,
    start_time,
    book_id: "b",
    book_name: "本",
    label: "ch01 の試行 1",
  }) as unknown as TraceItem;

describe("Console Home の数（#515）", () => {
  it("動いている本・あなたの番・脇に置いた章を、全部の本で数える", () => {
    const summary = statusSummary([
      row({ book_id: "a", alive: true, set_aside: 2, your_turn: [{ id: "revisions", title: "修正", count: 2 }] }),
      row({
        book_id: "b",
        alive: false,
        desired: "running",
        your_turn: [{ id: "questions", title: "質問", count: null }],
      }),
      row({ book_id: "c" }),
    ]);
    expect(summary.running).toBe(1);
    expect(summary.total).toBe(3);
    expect(summary.setAside).toBe(2);
    expect(summary.yourTurn.map((item) => [item.bookId, item.item.id])).toEqual([
      ["a", "revisions"],
      ["b", "questions"],
    ]);
    expect(summary.active.map((item) => item.book_id)).toEqual(["a", "b"]);
  });

  it("配布：公開中の本、公開のあとに直した本、控えが遅れている本", () => {
    const production = {
      target: "production" as const,
      label: "公開",
      book_version: "v",
      deployed_at: "2026-12-10T00:00:00Z",
      changes_since: 3,
    };
    const summary = deliverySummary([
      row({ book_id: "a", publish: [production] }),
      row({
        book_id: "b",
        publish: [{ ...production, changes_since: 0 }],
        backup: { state: "behind", label: "", error: null, last_push_at: null, unpushed: 2 },
      }),
      row({ book_id: "c" }),
    ]);
    expect(summary).toEqual({ published: 2, withChanges: 1, backupBehind: 1 });
  });

  it("費用は実行の始まった日ごとに足し、今月の分も出す（地方時の日付）", () => {
    const now = new Date(2026, 11, 14, 12);
    const runs = [
      run(new Date(2026, 11, 14, 9).toISOString(), 1.5),
      run(new Date(2026, 11, 14, 10).toISOString(), 0.5),
      run(new Date(2026, 11, 2, 9).toISOString(), 2),
      run(new Date(2026, 10, 30, 9).toISOString(), 10),
    ];
    const days = costByDay(runs, now, 14);
    expect(days).toHaveLength(14);
    expect(days[13]).toEqual({ day: "2026-12-14", cost: 2 });
    expect(days[0].day).toBe("2026-12-01");
    expect(days.find((day) => day.day === "2026-12-02")?.cost).toBe(2);
    expect(monthCost(runs, now)).toBe(4);
  });

  it("最近の失敗は、24 時間の中の不合格と失敗だけを新しい順に", () => {
    const now = new Date("2026-12-14T12:00:00Z");
    const problems = recentProblems(
      [
        trace("passed", "2026-12-14T11:00:00Z"),
        trace("failed", "2026-12-14T10:00:00Z"),
        trace("error", "2026-12-14T11:30:00Z"),
        trace("failed", "2026-12-12T10:00:00Z"),
      ],
      now,
    );
    expect(problems.map((item) => item.result)).toEqual(["error", "failed"]);
  });
});
