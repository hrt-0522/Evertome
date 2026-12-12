import type { StatusPlace, StatusWaitItem } from "../api/models";
import { roleLabel } from "./bookOverview";
import { formatDateTime } from "./format";

/**
 * 状態の画面（#379、docs/design/ui.md 9 節）の行の言葉。決め方（待ち・あなたの番）はサーバーで、
 * ここは言い方だけ。
 */

/** 今の場所：章・ノードの名前・役 */
export function placeText(place: StatusPlace | null): string {
  if (!place) return "ノードの切れ目";
  const parts = [place.chapter_id, place.label].filter(Boolean).join("・");
  return place.role ? `${parts}（${roleLabel(place.role)}）` : parts;
}

/** 待ち 1 つ。利用枠は戻る時刻を添える */
export function waitText(wait: StatusWaitItem): string {
  return wait.until ? `${wait.label}（${formatDateTime(wait.until)} まで）` : wait.label;
}
