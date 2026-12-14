import { backupName, nodeName, waitName } from "../i18n/vocab";
import type { StatusBackup, StatusPlace, StatusPublish, StatusWaitItem } from "../api/models";
import { roleLabel } from "./bookOverview";
import { i18n } from "../i18n";
import { formatDateTime } from "./format";

/**
 * 状態の画面（#379、docs/design/ui.md 9 節）の行の言葉。決め方（待ち・あなたの番）はサーバーで、
 * ここは言い方だけ。
 */

/** 今の場所：章・ノードの名前・役 */
export function placeText(place: StatusPlace | null): string {
  if (!place) return i18n.t("status.place.between");
  const parts = [place.chapter_id, nodeName(place.graph, place.node, place.label)]
    .filter(Boolean)
    .join(i18n.t("status.place.separator"));
  return place.role ? i18n.t("status.place.withRole", { place: parts, role: roleLabel(place.role) }) : parts;
}

/** 待ち 1 つ。利用枠は戻る時刻を添える */
export function waitText(wait: StatusWaitItem): string {
  const label = waitName(wait.kind);
  return wait.until ? i18n.t("status.waitUntil", { label, time: formatDateTime(wait.until) }) : label;
}

/** 控え（#101）：未設定・済み（最後に送った時刻）・送っていない記録の数・送れなかった */
export function backupText(backup: StatusBackup): string {
  if (backup.state === "behind") return i18n.t("status.backupBehind", { count: backup.unpushed });
  if (backup.state === "ok" && backup.last_push_at)
    return i18n.t("status.backupAt", { label: backupName(backup.state), time: formatDateTime(backup.last_push_at) });
  return backupName(backup.state);
}

/** 公開の先 1 つ（#101）：出した時刻と、そのあとに直した記録の数 */
export function publishText(item: StatusPublish): string {
  if (!item.deployed_at) return i18n.t("status.notDeployed");
  const at = formatDateTime(item.deployed_at);
  return item.changes_since ? i18n.t("status.changesSince", { time: at, count: item.changes_since }) : at;
}
