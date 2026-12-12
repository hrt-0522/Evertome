import type { StatusBackup, StatusPlace, StatusPublish, StatusWaitItem } from "../api/models";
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

/** 控え（#101）：未設定・済み（最後に送った時刻）・送っていない記録の数・送れなかった */
export function backupText(backup: StatusBackup): string {
  if (backup.state === "behind") return `送っていない記録 ${backup.unpushed} 件`;
  if (backup.state === "ok" && backup.last_push_at) return `${backup.label}（${formatDateTime(backup.last_push_at)}）`;
  return backup.label;
}

/** 公開の先 1 つ（#101）：出した時刻と、そのあとに直した記録の数 */
export function publishText(item: StatusPublish): string {
  if (!item.deployed_at) return "まだ出していない";
  const at = formatDateTime(item.deployed_at);
  return item.changes_since ? `${at}・あとで直した記録 ${item.changes_since} 件` : at;
}
