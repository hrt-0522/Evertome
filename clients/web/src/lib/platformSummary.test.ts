import { describe, expect, it } from "vitest";
import type { RunListItem, ScorePoint, TraceItem } from "../api/models";
import { generationSummary, observabilitySummary, scoreRow } from "./platformSummary";

const trace = (patch: Partial<TraceItem>): TraceItem =>
  ({
    id: "t",
    trace_id: "t",
    book_id: "b",
    book_name: "本",
    unit: "chapter",
    label: "章を書く",
    result: "passed",
    roles: [],
    span_count: 10,
    start_time: "2026-12-14T00:00:00Z",
    end_time: "2026-12-14T00:10:00Z",
    ...patch,
  }) as TraceItem;

describe("observabilitySummary", () => {
  it("トレースの数を単位ごとに、失敗の割合、仕事 1 つの時間の中央値と遅い 1 割を数える", () => {
    const traces = [
      trace({ id: "1", unit: "chapter", end_time: "2026-12-14T00:10:00Z", roles: ["writer", "content_reviewer"] }),
      trace({ id: "2", unit: "chapter", result: "failed", end_time: "2026-12-14T00:30:00Z", roles: ["writer"] }),
      trace({ id: "3", unit: "revision", result: "error", end_time: "2026-12-14T00:05:00Z", roles: ["fixer"] }),
      trace({ id: "4", unit: "revision", result: "running", end_time: null, roles: ["fixer"] }),
    ];
    const summary = observabilitySummary(traces);
    expect(summary.total).toBe(4);
    expect(summary.byUnit).toEqual([
      { unit: "chapter", count: 2 },
      { unit: "revision", count: 2 },
    ]);
    expect(summary.problems.map((item) => item.id)).toEqual(["2", "3"]);
    expect(summary.problemRate).toBeCloseTo(2 / 3); // 終わった 3 つのうち 2 つ
    // 終わった仕事の時間：10・30・5 分
    expect(summary.medianSeconds).toBe(600);
    expect(summary.slowSeconds).toBe(1800);
    expect(summary.roles).toEqual([
      { role: "fixer", count: 2 },
      { role: "writer", count: 2 },
      { role: "content_reviewer", count: 1 },
    ]);
    expect(summary.running).toBe(1);
  });

  it("トレースがなければ割合と時間は null", () => {
    const summary = observabilitySummary([]);
    expect(summary.problemRate).toBeNull();
    expect(summary.medianSeconds).toBeNull();
  });
});

describe("generationSummary", () => {
  const run = (patch: Partial<RunListItem>): RunListItem =>
    ({ run_id: "r", started_at: "2026-12-14T03:00:00Z", status: "completed", graph: "write", ...patch }) as RunListItem;

  it("今日始まった実行と、そのうち失敗した数、グラフごとの数", () => {
    const now = new Date("2026-12-14T12:00:00");
    const runs = [
      run({ run_id: "1", started_at: new Date(2026, 11, 14, 9).toISOString(), graph: "write" }),
      run({ run_id: "2", started_at: new Date(2026, 11, 14, 10).toISOString(), graph: "revise", status: "failed" }),
      run({ run_id: "3", started_at: new Date(2026, 11, 13, 22).toISOString(), graph: "write" }),
    ];
    const summary = generationSummary(runs, now);
    expect(summary.today).toBe(2);
    expect(summary.failedToday).toBe(1);
    expect(summary.byGraph).toEqual([
      { graph: "revise", count: 1 },
      { graph: "write", count: 1 },
    ]);
  });
});

describe("scoreRow", () => {
  const point = (patch: Partial<ScorePoint>): ScorePoint =>
    ({
      run_id: "r",
      finished_at: "2026-12-10T00:00:00Z",
      book_version: "v",
      rubric: "default",
      name: "採点",
      chapters: 4,
      scored: 4,
      passed: 3,
      mean_score: 3.5,
      ...patch,
    }) as ScorePoint;

  it("いちばん新しい点と、1 つ前からの差", () => {
    const row = scoreRow([
      point({ run_id: "a", finished_at: "2026-12-10T00:00:00Z", mean_score: 3.5 }),
      point({ run_id: "b", finished_at: "2026-12-12T00:00:00Z", mean_score: 4.0 }),
    ]);
    expect(row?.latest.run_id).toBe("b");
    expect(row?.delta).toBeCloseTo(0.5);
    expect(row?.points).toEqual([3.5, 4.0]);
  });

  it("点がなければ null、1 つだけなら差は null", () => {
    expect(scoreRow([])).toBeNull();
    expect(scoreRow([point({})])?.delta).toBeNull();
  });
});
