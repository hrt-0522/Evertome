import type { DailyUsage } from "../api/models";
import { localDay } from "./consoleHome";

/**
 * 費用（#541、ADR 0104）：本と日ごとの費用の API（GET /usage/daily、#534）の答えを、画面の数にする。
 * 日はサーバーが画面の時差で区切って返す。記録のない日と本は来ないので、ここで 0 を埋める。
 */

/** 読む範囲。1 回読んで、ホーム・本・観測のどれもこの控えから数える（API の上限の 366 日） */
export const USAGE_DAYS = 366;

export function usageWindow(now: Date): { until: string; days: number; utc_offset_minutes: number } {
  return { until: localDay(now), days: USAGE_DAYS, utc_offset_minutes: -now.getTimezoneOffset() };
}

export interface DayCost {
  day: string;
  cost: number;
}

function forBook(rows: DailyUsage[], bookId?: string): DailyUsage[] {
  return bookId ? rows.filter((row) => row.book_id === bookId) : rows;
}

/** 今日までの days 日の、日ごとの費用（本をまたいで足す。bookId があればその本だけ） */
export function costByDay(rows: DailyUsage[], now: Date, days: number, bookId?: string): DayCost[] {
  const totals = new Map<string, number>();
  for (const row of forBook(rows, bookId)) totals.set(row.date, (totals.get(row.date) ?? 0) + row.cost_usd);
  const result: DayCost[] = [];
  for (let back = days - 1; back >= 0; back -= 1) {
    const day = localDay(new Date(now.getFullYear(), now.getMonth(), now.getDate() - back));
    result.push({ day, cost: totals.get(day) ?? 0 });
  }
  return result;
}

/** 今月 1 日から今日までの費用 */
export function monthCost(rows: DailyUsage[], now: Date, bookId?: string): number {
  const first = localDay(new Date(now.getFullYear(), now.getMonth(), 1));
  return forBook(rows, bookId)
    .filter((row) => row.date >= first)
    .reduce((sum, row) => sum + row.cost_usd, 0);
}

/** 読んだ範囲（366 日）の費用の合計 */
export function totalCost(rows: DailyUsage[], bookId?: string): number {
  return forBook(rows, bookId).reduce((sum, row) => sum + row.cost_usd, 0);
}
