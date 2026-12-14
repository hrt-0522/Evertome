import { useTranslation } from "react-i18next";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { useChapterDiff, useDeployments, useVersionChanges, useVersions } from "../api/hooks";
import type { ChapterChange, DiffBlock, VersionEntry } from "../api/models";
import { changeText, publishedLabels } from "../lib/changeLog";
import { formatDateTime } from "../lib/format";
import { type ChangesSearch, SECTION_LABELS, changesLink, chapterLink } from "../lib/router";

const BLOCK_STYLE: Record<DiffBlock["kind"], string> = {
  same: "text-muted-foreground",
  added: "border-l-2 border-success/70 bg-success/10 text-success",
  removed: "border-l-2 border-destructive/70 bg-destructive/10 text-destructive line-through decoration-destructive/50",
  skipped: "text-muted-foreground italic",
};
/** 章 1 つの本文の差分。開いたときだけ読む */
function ChapterDiffView({ bookId, version, change }: { bookId: string; version: string; change: ChapterChange }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const diff = useChapterDiff(bookId, version, change.chapter_id, open);
  const name = [change.chapter_id, change.title].filter(Boolean).join(" ");
  return (
    <li>
      <details onToggle={(event) => setOpen(event.currentTarget.open)} className="border-border rounded-lg border">
        <summary className="flex cursor-pointer items-baseline gap-3 px-3 py-2 text-[12.5px]">
          <span className="text-foreground min-w-0 flex-1">{name}</span>
          <span className="text-foreground">{changeText(change)}</span>
        </summary>
        <div className="border-border space-y-1 border-t px-3 py-2">
          {diff.error && <p className="text-destructive text-[12px]">{diff.error}</p>}
          {diff.loading && <p className="text-muted-foreground text-[12px]">{t("changes.loadingDiff")}</p>}
          {diff.data && (
            <ol aria-label={t("changes.diff", { name })} className="space-y-1 text-[12.5px] leading-relaxed">
              {diff.data.blocks.map((block, index) => (
                <li key={index} className={`rounded px-2 py-1 whitespace-pre-wrap ${BLOCK_STYLE[block.kind]}`}>
                  {block.kind === "skipped" ? (
                    t("changes.skipped", { count: block.count })
                  ) : (
                    <>
                      {(block.kind === "added" || block.kind === "removed") && (
                        <span className="sr-only">{t(`changes.${block.kind}`)}</span>
                      )}
                      {block.text}
                    </>
                  )}
                </li>
              ))}
            </ol>
          )}
          <Link
            {...chapterLink(bookId, change.chapter_id)}
            className="text-primary inline-block text-[12px] hover:underline"
          >
            {t("changes.openDraft")}
          </Link>
        </div>
      </details>
    </li>
  );
}

function VersionChangesView({ bookId, entry }: { bookId: string; entry: VersionEntry }) {
  const { t } = useTranslation();
  const changes = useVersionChanges(bookId, entry.commit);
  const data = changes.data;
  return (
    <section aria-label={t("changes.inThisRecord")} className="glass space-y-3 rounded-2xl p-5">
      <div>
        <h2 className="text-foreground text-[15px] font-semibold">{entry.message}</h2>
        <p className="text-muted-foreground text-[12px]">
          {formatDateTime(entry.recorded_at)}
          {t("changes.separator")}
          <span className="font-mono">{entry.short}</span>
          {data && (data.parent ? t("changes.comparedWithParent") : t("changes.firstRecord"))}
        </p>
      </div>
      {changes.error && <p className="text-destructive text-[12px]">{changes.error}</p>}
      {changes.loading && <p className="text-muted-foreground text-[12.5px]">{t("changes.loading")}</p>}
      {data && data.chapters.length === 0 && (
        <p className="text-muted-foreground text-[12.5px]">{t("changes.noChapters")}</p>
      )}
      {data && data.chapters.length > 0 && (
        <ul aria-label={t("changes.chapters")} className="space-y-1.5">
          {data.chapters.map((change) => (
            <ChapterDiffView key={change.chapter_id} bookId={bookId} version={entry.commit} change={change} />
          ))}
        </ul>
      )}
      {data && data.other_files > 0 && (
        <p className="text-muted-foreground text-[12px]">{t("changes.otherFiles", { count: data.other_files })}</p>
      )}
    </section>
  );
}

/**
 * 変更の記録（#239、docs/design/ui.md 2 節「届ける」）：本のバージョンの記録ごとに、直した章と本文の差分。
 * 本は完成せず直し続けるので、いつ何を直したかを見せて鮮度を伝える。記録は新しい順で、公開に出した
 * 記録には印を付ける。選んだ記録は URL に残す。
 */
export function ChangesPage({ bookId, search }: { bookId: string; search: ChangesSearch }) {
  const { t } = useTranslation();
  const versions = useVersions(bookId);
  const deployments = useDeployments(bookId);
  const entries = versions.entries ?? [];
  const selected = entries.find((entry) => entry.commit === search.version) ?? entries[0] ?? null;
  const history = deployments.data?.history ?? [];

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div>
        <h1 className="text-foreground text-[22px] font-semibold">{SECTION_LABELS.changes}</h1>
        <p className="text-muted-foreground mt-1 text-[13px]">{t("changes.about")}</p>
      </div>
      {versions.error && <p className="text-destructive text-[12px]">{versions.error}</p>}
      {versions.entries && entries.length === 0 && (
        <p className="text-muted-foreground text-[12.5px]">{t("changes.empty")}</p>
      )}
      {entries.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <nav aria-label={t("changes.records")} className="glass rounded-2xl p-2">
            <ol className="divide-border divide-y">
              {entries.map((entry) => {
                const current = entry.commit === selected?.commit;
                const published = publishedLabels(history, entry.commit);
                return (
                  <li key={entry.commit}>
                    <Link
                      {...changesLink(bookId, entry.commit)}
                      replace
                      aria-current={current ? "true" : undefined}
                      className={`hover:bg-muted block rounded-lg px-3 py-2 text-[12.5px] ${current ? "bg-accent" : ""}`}
                    >
                      <span className="text-muted-foreground block text-[11.5px]">
                        {formatDateTime(entry.recorded_at)}
                      </span>
                      <span className="text-foreground block">{entry.message}</span>
                      {published.length > 0 && (
                        <span className="mt-1 flex gap-1">
                          {published.map((label) => (
                            <span key={label} className="bg-primary/10 text-primary rounded px-1.5 py-0.5 text-[11px]">
                              {label}
                            </span>
                          ))}
                        </span>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ol>
            {versions.hasOlder && (
              <button
                type="button"
                onClick={() => void versions.loadOlder()}
                disabled={versions.loadingOlder}
                className="border-border text-foreground hover:bg-muted mt-2 w-full rounded-lg border px-3 py-1.5 text-[12.5px] disabled:opacity-50"
              >
                {t("changes.older")}
              </button>
            )}
          </nav>
          {selected && <VersionChangesView key={selected.commit} bookId={bookId} entry={selected} />}
        </div>
      )}
    </div>
  );
}
