import { useTranslation } from "react-i18next";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { useChapterDiff, useDeployments, useVersionChanges, useVersions } from "../api/hooks";
import type { ChapterChange, DiffBlock, VersionEntry } from "../api/models";
import { changeText, publishedLabels } from "../lib/changeLog";
import { formatDateTime } from "../lib/format";
import { type ChangesSearch, SECTION_LABELS, changesLink, chapterLink } from "../lib/router";

const BLOCK_STYLE: Record<DiffBlock["kind"], string> = {
  same: "text-slate-400",
  added: "border-l-2 border-emerald-400/70 bg-emerald-400/10 text-emerald-100",
  removed: "border-l-2 border-rose-400/70 bg-rose-400/10 text-rose-100 line-through decoration-rose-300/50",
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
      <details onToggle={(event) => setOpen(event.currentTarget.open)} className="rounded-lg border border-white/5">
        <summary className="flex cursor-pointer items-baseline gap-3 px-3 py-2 text-[12.5px]">
          <span className="min-w-0 flex-1 text-slate-100">{name}</span>
          <span className="text-slate-300">{changeText(change)}</span>
        </summary>
        <div className="space-y-1 border-t border-white/5 px-3 py-2">
          {diff.error && <p className="text-[12px] text-rose-400">{diff.error}</p>}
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
            className="inline-block text-[12px] text-cyan-200 hover:underline"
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
        <h2 className="text-[15px] font-semibold text-slate-100">{entry.message}</h2>
        <p className="text-muted-foreground text-[12px]">
          {formatDateTime(entry.recorded_at)}
          {t("changes.separator")}
          <span className="font-mono">{entry.short}</span>
          {data && (data.parent ? t("changes.comparedWithParent") : t("changes.firstRecord"))}
        </p>
      </div>
      {changes.error && <p className="text-[12px] text-rose-400">{changes.error}</p>}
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
        <h1 className="text-[22px] font-semibold text-slate-50">{SECTION_LABELS.changes}</h1>
        <p className="mt-1 text-[13px] text-slate-400">{t("changes.about")}</p>
      </div>
      {versions.error && <p className="text-[12px] text-rose-400">{versions.error}</p>}
      {versions.entries && entries.length === 0 && (
        <p className="text-muted-foreground text-[12.5px]">{t("changes.empty")}</p>
      )}
      {entries.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <nav aria-label={t("changes.records")} className="glass rounded-2xl p-2">
            <ol className="divide-y divide-white/5">
              {entries.map((entry) => {
                const current = entry.commit === selected?.commit;
                const published = publishedLabels(history, entry.commit);
                return (
                  <li key={entry.commit}>
                    <Link
                      {...changesLink(bookId, entry.commit)}
                      replace
                      aria-current={current ? "true" : undefined}
                      className={`block rounded-lg px-3 py-2 text-[12.5px] hover:bg-white/5 ${current ? "bg-white/10" : ""}`}
                    >
                      <span className="text-muted-foreground block text-[11.5px]">
                        {formatDateTime(entry.recorded_at)}
                      </span>
                      <span className="block text-slate-200">{entry.message}</span>
                      {published.length > 0 && (
                        <span className="mt-1 flex gap-1">
                          {published.map((label) => (
                            <span
                              key={label}
                              className="rounded bg-cyan-400/10 px-1.5 py-0.5 text-[11px] text-cyan-200"
                            >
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
                className="mt-2 w-full rounded-lg border border-white/10 px-3 py-1.5 text-[12.5px] text-slate-300 hover:bg-white/5 disabled:opacity-50"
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
