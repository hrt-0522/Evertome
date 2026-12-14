import type { BookStatusRow, TraceItem, YourTurn } from "../api/models";

/**
 * Console Home（#515、ADR 0100）の数。決め方（待ち・あなたの番）はサーバーの状態（GET /status）で、
 * ここは全部の本をまとめて数えるだけ。費用は lib/usage.ts（GET /usage/daily、#541）。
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

const DAY_MS = 24 * 60 * 60 * 1000;

/** 24 時間の中で、不合格・失敗に終わった仕事（新しい順） */
export function recentProblems(traces: TraceItem[], now: Date): TraceItem[] {
  return traces
    .filter((trace) => trace.result === "failed" || trace.result === "error")
    .filter((trace) => now.getTime() - new Date(trace.start_time).getTime() <= DAY_MS)
    .sort((left, right) => right.start_time.localeCompare(left.start_time));
}
