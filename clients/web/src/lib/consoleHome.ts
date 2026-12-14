import type { BookStatusRow, RunListItem, TraceItem, YourTurn } from "../api/models";

/**
 * Console Home（#515、ADR 0100）の数。決め方（待ち・あなたの番）はサーバーの状態（GET /status）で、
 * ここは全部の本をまとめて数えるだけ。費用は実行ごとの合計（RunTotals.cost_usd）を始まった日で足す。
 */

export interface YourTurnEntry {
  bookId: string;
  title: string;
  item: YourTurn;
}

export interface StatusSummary {
  running: number;
  total: number;
  setAside: number;
  yourTurn: YourTurnEntry[];
  /** 動いているか、動かしたい本（動いているものを先に） */
  active: BookStatusRow[];
}

export function statusSummary(rows: BookStatusRow[]): StatusSummary {
  const active = rows
    .filter((row) => row.alive || row.desired === "running")
    .sort((left, right) => Number(right.alive) - Number(left.alive));
  return {
    running: rows.filter((row) => row.alive).length,
    total: rows.length,
    setAside: rows.reduce((sum, row) => sum + row.set_aside, 0),
    yourTurn: rows.flatMap((row) => row.your_turn.map((item) => ({ bookId: row.book_id, title: row.title, item }))),
    active,
  };
}

export interface DeliverySummary {
  /** 公開（本番）に出ている本 */
  published: number;
  /** 公開のあとに直した記録がある本（出し直せる） */
  withChanges: number;
  /** 控えに送っていない記録がある・送れなかった本 */
  backupBehind: number;
}

export function deliverySummary(rows: BookStatusRow[]): DeliverySummary {
  const production = (row: BookStatusRow) =>
    row.publish.find((item) => item.target === "production" && item.deployed_at !== null);
  return {
    published: rows.filter((row) => production(row)).length,
    withChanges: rows.filter((row) => (production(row)?.changes_since ?? 0) > 0).length,
    backupBehind: rows.filter((row) => row.backup.state === "behind" || row.backup.state === "error").length,
  };
}

/** 地方時の日付（YYYY-MM-DD） */
export function localDay(date: Date): string {
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export interface DayCost {
  day: string;
  cost: number;
}

/** 今日までの days 日の、日ごとの費用（実行の始まった日で数える） */
export function costByDay(runs: RunListItem[], now: Date, days: number): DayCost[] {
  const totals = new Map<string, number>();
  for (const run of runs) {
    const day = localDay(new Date(run.started_at));
    totals.set(day, (totals.get(day) ?? 0) + run.totals.cost_usd);
  }
  const result: DayCost[] = [];
  for (let back = days - 1; back >= 0; back -= 1) {
    const date = new Date(now.getFullYear(), now.getMonth(), now.getDate() - back);
    const day = localDay(date);
    result.push({ day, cost: totals.get(day) ?? 0 });
  }
  return result;
}

/** 今月（地方時）に始まった実行の費用 */
export function monthCost(runs: RunListItem[], now: Date): number {
  return runs
    .filter((run) => {
      const started = new Date(run.started_at);
      return started.getFullYear() === now.getFullYear() && started.getMonth() === now.getMonth();
    })
    .reduce((sum, run) => sum + run.totals.cost_usd, 0);
}

const DAY_MS = 24 * 60 * 60 * 1000;

/** 24 時間の中で、不合格・失敗に終わった仕事（新しい順） */
export function recentProblems(traces: TraceItem[], now: Date): TraceItem[] {
  return traces
    .filter((trace) => trace.result === "failed" || trace.result === "error")
    .filter((trace) => now.getTime() - new Date(trace.start_time).getTime() <= DAY_MS)
    .sort((left, right) => right.start_time.localeCompare(left.start_time));
}
