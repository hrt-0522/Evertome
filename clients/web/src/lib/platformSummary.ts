import type { RunListItem, ScorePoint, TraceItem } from "../api/models";
import { localDay } from "./consoleHome";

/**
 * 基盤のトップ（#514、ADR 0102）の、本をまたいだ要約。数え方の元はサーバー（トレースの一覧・実行の一覧・
 * 状態・採点の推移）で、ここは並べて数えるだけ。
 */

const PROBLEM = new Set<TraceItem["result"]>(["failed", "error"]);

function secondsOf(item: TraceItem): number | null {
  if (!item.end_time) return null;
  return (Date.parse(item.end_time) - Date.parse(item.start_time)) / 1000;
}

/** 並べた値の q の位置（0〜1。近い順位の値を取る） */
function quantile(sorted: number[], q: number): number | null {
  if (sorted.length === 0) return null;
  const index = Math.min(sorted.length - 1, Math.max(0, Math.ceil(q * sorted.length) - 1));
  return sorted[index];
}

function countBy<T extends string>(values: T[]): { key: T; count: number }[] {
  const counts = new Map<T, number>();
  for (const value of values) counts.set(value, (counts.get(value) ?? 0) + 1);
  return [...counts.entries()]
    .map(([key, count]) => ({ key, count }))
    .sort((left, right) => right.count - left.count || left.key.localeCompare(right.key));
}

export interface ObservabilitySummary {
  total: number;
  running: number;
  byUnit: { unit: string; count: number }[];
  /** 不合格・失敗に終わったトレース（新しい順はサーバーの並びのまま） */
  problems: TraceItem[];
  /** 終わったトレースのうち、不合格・失敗の割合 */
  problemRate: number | null;
  /** 終わった仕事 1 つの時間の中央値と、遅い方 1 割の境目（秒） */
  medianSeconds: number | null;
  slowSeconds: number | null;
  /** 役ごとに、加わった仕事の数（多い順） */
  roles: { role: string; count: number }[];
}

export function observabilitySummary(traces: TraceItem[]): ObservabilitySummary {
  const finished = traces.filter((item) => item.end_time);
  const durations = finished
    .map(secondsOf)
    .filter((value): value is number => value !== null)
    .sort((left, right) => left - right);
  const problems = traces.filter((item) => PROBLEM.has(item.result));
  return {
    total: traces.length,
    running: traces.filter((item) => item.result === "running").length,
    byUnit: countBy(traces.map((item) => item.unit)).map(({ key, count }) => ({ unit: key, count })),
    problems,
    problemRate: finished.length > 0 ? problems.length / finished.length : null,
    medianSeconds: quantile(durations, 0.5),
    slowSeconds: quantile(durations, 0.9),
    roles: countBy(traces.flatMap((item) => item.roles)).map(({ key, count }) => ({ role: key, count })),
  };
}

export interface GenerationSummary {
  /** 今日（地方時）始まった実行 */
  today: number;
  failedToday: number;
  byGraph: { graph: string; count: number }[];
}

export function generationSummary(runs: RunListItem[], now: Date): GenerationSummary {
  const day = localDay(now);
  const today = runs.filter((run) => localDay(new Date(run.started_at)) === day);
  return {
    today: today.length,
    failedToday: today.filter((run) => run.status === "failed").length,
    byGraph: countBy(today.map((run) => run.graph)).map(({ key, count }) => ({ graph: key, count })),
  };
}

export interface ScoreRow {
  latest: ScorePoint;
  /** 1 つ前の採点からの平均点の差（どちらかに平均点がなければ null） */
  delta: number | null;
  /** 古い順の平均点（小さな線のグラフ用） */
  points: number[];
}

export function scoreRow(points: ScorePoint[]): ScoreRow | null {
  if (points.length === 0) return null;
  const sorted = [...points].sort((left, right) => left.finished_at.localeCompare(right.finished_at));
  const latest = sorted[sorted.length - 1];
  const previous = sorted.length > 1 ? sorted[sorted.length - 2] : null;
  const delta =
    previous && latest.mean_score != null && previous.mean_score != null
      ? latest.mean_score - previous.mean_score
      : null;
  return {
    latest,
    delta,
    points: sorted.map((point) => point.mean_score).filter((value): value is number => value != null),
  };
}
