import { describe, expect, it } from "vitest";
import type { DailyUsage } from "../api/models";
import { costByDay, monthCost, totalCost, usageWindow } from "./usage";

const usage = (date: string, book_id: string, cost_usd: number): DailyUsage =>
  ({
    date,
    book_id,
    cost_usd,
    agent_calls: 1,
    input_tokens: 0,
    output_tokens: 0,
    cache_read_tokens: 0,
    cache_creation_tokens: 0,
  }) as DailyUsage;

const rows = [
  usage("2026-11-30", "a", 10),
  usage("2026-12-02", "a", 1),
  usage("2026-12-02", "b", 1),
  usage("2026-12-14", "b", 2),
];

describe("usage", () => {
  it("今日までの日ごとの費用を、記録のない日は 0 で埋めて、本をまたいで足す", () => {
    const now = new Date(2026, 11, 14, 12);
    const days = costByDay(rows, now, 14);
    expect(days).toHaveLength(14);
    expect(days[0]).toEqual({ day: "2026-12-01", cost: 0 });
    expect(days.find((day) => day.day === "2026-12-02")?.cost).toBe(2);
    expect(days[13]).toEqual({ day: "2026-12-14", cost: 2 });
  });

  it("本で絞れる", () => {
    const now = new Date(2026, 11, 14, 12);
    expect(costByDay(rows, now, 1, "a")).toEqual([{ day: "2026-12-14", cost: 0 }]);
    expect(totalCost(rows, "a")).toBe(11);
    expect(monthCost(rows, now, "a")).toBe(1);
  });

  it("今月の費用は今月 1 日からの合計", () => {
    expect(monthCost(rows, new Date(2026, 11, 14, 12))).toBe(4);
  });

  it("問い合わせの範囲：今日（地方時）までと、画面の時差（分）", () => {
    const now = new Date(2026, 11, 14, 12);
    const window = usageWindow(now);
    expect(window.until).toBe("2026-12-14");
    expect(window.utc_offset_minutes).toBe(-now.getTimezoneOffset());
    expect(window.days).toBe(366);
  });
});
