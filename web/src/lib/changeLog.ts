import { i18n } from "../i18n";
import type { ChapterChange, Deployment } from "../api/models";

/**
 * 変更の記録（#239、docs/design/ui.md）の言葉。何が変わったかの決め方はサーバー
 * （application/change_log.py）で、ここは言い方だけ。
 */

/** 章 1 つ：足した・直した・消したと、足した（+）・消した（−）まとまりの数 */
export function changeText(change: ChapterChange): string {
  const counts = [change.added > 0 ? `+${change.added}` : null, change.removed > 0 ? `−${change.removed}` : null]
    .filter(Boolean)
    .join(i18n.t("changes.countSeparator"));
  const status = i18n.t(`changes.status.${change.status}`);
  return counts ? i18n.t("changes.withCounts", { status, counts }) : status;
}

/** その記録（本のバージョン）を出せた公開の先の印（テスト公開・公開の順） */
export function publishedLabels(
  history: Pick<Deployment, "environment" | "book_version" | "status">[],
  version: string,
): string[] {
  const targets = new Set(
    history
      .filter((item) => item.book_version === version && item.status === "succeeded")
      .map((item) => item.environment),
  );
  return (["preview", "production"] as const)
    .filter((target) => targets.has(target))
    .map((target) => i18n.t(`changes.published.${target}`));
}
