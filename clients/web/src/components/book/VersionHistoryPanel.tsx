import { useTranslation } from "react-i18next";
import { History } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import { useAwaitJob, useBackup, useInvalidate, useStore, useVersions } from "../../api/hooks";
import type { BackupStatus, Book } from "../../api/models";
import { queryKeys } from "../../api/queries";
import { formatDateTime } from "../../lib/format";

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

const INPUT =
  "min-w-0 flex-1 rounded-lg border border-border bg-popover px-2.5 py-1.5 font-mono text-[12.5px] text-foreground disabled:opacity-50";
const QUIET_BUTTON =
  "rounded-lg border border-border px-3 py-1.5 text-[12.5px] text-foreground hover:bg-muted disabled:opacity-50";

// 画面に出す記録の数（API は 1 ページ 50 件で返す）
const SHOWN_AT_FIRST = 8;

/**
 * バージョンの記録（#86）：本のフォルダの git に、区切りのたびに道具が記録する。
 * 控えとして、本ごとの非公開の GitHub リポジトリにも送る。リポジトリは本を作ったときに道具が作る。
 * 作れなかった本や前からある本は、ここで作るか URL を入れる（#100）。
 * 記録は区切って読む（古い記録は「さらに古い記録」で足す。記録が増えた知らせで、読んだページを読み直す。#148・#150・#352）。
 */
export function VersionHistoryPanel({ book }: { book: Book }) {
  const { t } = useTranslation();
  const versions = useVersions(book.id);
  const backupQuery = useBackup(book.id);
  const backup = backupQuery.data;
  const store = useStore();
  const invalidate = useInvalidate();
  const [showAll, setShowAll] = useState(false);
  const { entries, hasOlder, loadingOlder } = versions;
  const error = versions.error ?? backupQuery.error;

  const loadOlder = async () => {
    await versions.loadOlder();
    setShowAll(true);
  };

  const changeBackup = (value: BackupStatus) => {
    store(queryKeys.backup(book.id), value);
    invalidate(queryKeys.versions(book.id)); // 控えの先を決めると記録が始まるので、一覧も読み直す
  };

  const list = entries ?? [];
  const shown = showAll ? list : list.slice(0, SHOWN_AT_FIRST);
  return (
    <div className="glass space-y-4 rounded-2xl p-5">
      <div className="flex items-center gap-3">
        <div className="bg-function/10 text-function grid h-10 w-10 place-items-center rounded-xl">
          <History size={20} />
        </div>
        <div className="flex-1">
          <div className="text-foreground text-[15px] font-semibold">{t("versions.title")}</div>
          <div className="text-muted-foreground text-[12.5px]">{t("versions.about")}</div>
        </div>
      </div>
      {error && <p className="text-destructive text-[12px]">{error}</p>}
      {backup && <BackupForm book={book} backup={backup} onChange={changeBackup} />}
      {entries && list.length === 0 && <p className="text-muted-foreground text-[12.5px]">{t("versions.empty")}</p>}
      {shown.length > 0 && (
        <ol aria-label={t("versions.title")} className="divide-border border-border divide-y rounded-xl border">
          {shown.map((entry) => (
            <li key={entry.commit} className="flex items-baseline gap-3 px-3 py-2 text-[12.5px]">
              <span className="text-muted-foreground w-36 shrink-0">{formatDateTime(entry.recorded_at)}</span>
              <span className="text-foreground min-w-0 flex-1">{entry.message}</span>
              <span className="text-muted-foreground shrink-0 text-[11.5px]">
                {entry.files_changed > 0 && t("versions.files", { count: entry.files_changed })}
                <span className="font-mono">{entry.short}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
      <div className="flex gap-2">
        {list.length > SHOWN_AT_FIRST && (
          <button type="button" className={QUIET_BUTTON} onClick={() => setShowAll(!showAll)}>
            {showAll ? t("versions.newestOnly") : t("versions.more", { count: list.length })}
          </button>
        )}
        {showAll && hasOlder && (
          <button type="button" disabled={loadingOlder} className={QUIET_BUTTON} onClick={() => void loadOlder()}>
            {loadingOlder ? t("versions.loading") : t("versions.older")}
          </button>
        )}
      </div>
      {list.length > 0 && (
        <p className="text-muted-foreground text-[11.5px]">
          {t("versions.diffBefore")}
          <span className="font-mono">git log -p</span>
          {t("versions.diffAfter")}
        </p>
      )}
    </div>
  );
}

/** 控えの先（本ごとの非公開の GitHub リポジトリ）と、送った状態。 */
function BackupForm({
  book,
  backup,
  onChange,
}: {
  book: Book;
  backup: BackupStatus;
  onChange: (value: BackupStatus) => void;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(!backup.remote_url);
  const [draft, setDraft] = useState(backup.remote_url);
  const [busy, setBusy] = useState<"save" | "push" | "create" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const awaitJob = useAwaitJob();

  // 作る・送るは仕事（202）。終わるまで仕事の知らせで待ち、控えの状態を読み直す（#269）
  const sendOrCreate = async (kind: "push" | "create") => {
    await awaitJob(
      kind === "create" ? await api.createBackupRepository(book.id, backup.etag) : await api.pushBackup(book.id),
    );
    return api.backup(book.id);
  };

  const run = async (kind: "save" | "push" | "create") => {
    setBusy(kind);
    setError(null);
    try {
      const value = kind === "save" ? await api.setBackupRemote(book.id, draft, backup.etag) : await sendOrCreate(kind);
      onChange(value);
      setDraft(value.remote_url);
      if (kind !== "push") setOpen(!value.remote_url);
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-2">
      {!backup.remote_url && (
        <div className="border-function/20 bg-function/5 text-foreground flex items-center gap-3 rounded-xl border p-3 text-[12.5px]">
          <div className="min-w-0 flex-1">
            {book.publish_slug
              ? t("versions.createAbout", { repo: `book-${book.publish_slug}` })
              : t("versions.needSlug")}
          </div>
          {book.publish_slug && (
            <button
              type="button"
              disabled={busy !== null}
              className="bg-function text-foreground shrink-0 rounded-lg px-3 py-1.5 text-[12.5px] disabled:opacity-50"
              onClick={() => void run("create")}
            >
              {busy === "create" ? t("versions.creating") : t("versions.create")}
            </button>
          )}
        </div>
      )}
      {open ? (
        <form
          className="border-border space-y-2 rounded-xl border p-3"
          onSubmit={(event) => {
            event.preventDefault();
            void run("save");
          }}
        >
          <label className="text-muted-foreground flex items-center gap-2 text-[12.5px]">
            <span className="w-40 shrink-0">{t("versions.url")}</span>
            <input
              aria-label={t("versions.url")}
              className={INPUT}
              value={draft}
              disabled={busy !== null}
              placeholder={t("versions.placeholder")}
              onChange={(event) => setDraft(event.target.value)}
            />
          </label>
          <p className="text-muted-foreground text-[11.5px]">{t("versions.urlHint")}</p>
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy !== null || draft.trim() === backup.remote_url}
              className="bg-function text-foreground rounded-lg px-3 py-1.5 text-[12.5px] disabled:opacity-50"
            >
              {busy === "save" ? t("versions.sending") : t("versions.saveAndSend")}
            </button>
            {backup.remote_url && (
              <button
                type="button"
                disabled={busy !== null}
                className={QUIET_BUTTON}
                onClick={() => {
                  setDraft(backup.remote_url);
                  setOpen(false);
                  setError(null);
                }}
              >
                {t("versions.cancel")}
              </button>
            )}
          </div>
        </form>
      ) : (
        <div className="text-muted-foreground flex items-center gap-3 text-[12.5px]">
          <div className="min-w-0 flex-1 space-y-0.5">
            <div className="truncate">
              {t("versions.backup")}
              <span className="text-foreground font-mono">{backup.remote_url}</span>
            </div>
            <div>
              {backup.unpushed === 0
                ? t("versions.allSent", { time: formatDateTime(backup.last_push_at) })
                : t("versions.unsent", { count: backup.unpushed })}
            </div>
          </div>
          {backup.unpushed > 0 && (
            <button type="button" disabled={busy !== null} className={QUIET_BUTTON} onClick={() => void run("push")}>
              {busy === "push" ? t("versions.sending") : t("versions.sendNow")}
            </button>
          )}
          <button type="button" disabled={busy !== null} className={QUIET_BUTTON} onClick={() => setOpen(true)}>
            {t("versions.change")}
          </button>
        </div>
      )}
      {backup.last_error && (
        <p className="text-warning text-[12px] whitespace-pre-wrap">
          {t("versions.failed", { error: backup.last_error })}
        </p>
      )}
      {error && <p className="text-destructive text-[12px] whitespace-pre-wrap">{error}</p>}
    </div>
  );
}
