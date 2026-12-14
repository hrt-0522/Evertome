import { describe, expect, it } from "vitest";
import type { BookStatusRow, TraceItem } from "../api/models";
import { deliverySummary, recentProblems, statusSummary } from "./consoleHome";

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
