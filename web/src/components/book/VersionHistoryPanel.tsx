import { History } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import type { BackupStatus, Book, VersionEntry } from "../../api/types";
import { formatDateTime } from "../../lib/format";
import { useReloadOn } from "../../api/useEvents";

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

const INPUT =
  "min-w-0 flex-1 rounded-lg border border-white/10 bg-slate-950/60 px-2.5 py-1.5 font-mono text-[12.5px] text-slate-100 disabled:opacity-50";
const QUIET_BUTTON =
  "rounded-lg border border-white/10 px-3 py-1.5 text-[12.5px] text-slate-300 hover:bg-white/5 disabled:opacity-50";

// 画面に出す記録の数（API は 1 ページ 50 件で返す）
const SHOWN_AT_FIRST = 8;

/**
 * バージョンの記録（#86）：本のフォルダの git に、区切りのたびに道具が記録する。
 * 控えとして、本ごとの非公開の GitHub リポジトリにも送る。リポジトリは本を作ったときに道具が作る。
 * 作れなかった本や前からある本は、ここで作るか URL を入れる（#100）。
 * 記録は区切って読む（最初のページは記録が増えた知らせで読み直し、古い記録は「さらに古い記録」で足す。#148・#150）。
 */
export function VersionHistoryPanel({ book }: { book: Book }) {
  const [entries, setEntries] = useState<VersionEntry[] | null>(null);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [olderLoaded, setOlderLoaded] = useState(false);
  const [backup, setBackup] = useState<BackupStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const [loadingOlder, setLoadingOlder] = useState(false);

  const load = useCallback(() => {
    Promise.all([api.backup(book.id), olderLoaded ? null : api.versions(book.id)])
      .then(([backupValue, page]) => {
        setBackup(backupValue);
        // 古い記録まで読んだあとは、一覧を最初のページに戻さない（控えの状態だけ読み直す）
        if (page) {
          setEntries(page.items);
          setNextCursor(page.next_cursor);
        }
        setError(null);
      })
      .catch((caught) => setError(errorText(caught)));
  }, [book.id, olderLoaded]);

  useEffect(() => {
    load();
  }, [load]);
  useReloadOn({ bookId: book.id, types: ["versions.updated"] }, load);

  const loadOlder = async () => {
    if (!nextCursor) return;
    setLoadingOlder(true);
    try {
      const page = await api.versions(book.id, nextCursor);
      setEntries((current) => [...(current ?? []), ...page.items]);
      setNextCursor(page.next_cursor);
      setOlderLoaded(true);
      setShowAll(true);
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setLoadingOlder(false);
    }
  };

  const changeBackup = (value: BackupStatus) => {
    setBackup(value);
    load(); // 控えの先を決めると記録が始まるので、一覧も読み直す
  };

  const list = entries ?? [];
  const shown = showAll ? list : list.slice(0, SHOWN_AT_FIRST);
  return (
    <div className="glass space-y-4 rounded-2xl p-5">
      <div className="flex items-center gap-3">
        <div className="grid h-10 w-10 place-items-center rounded-xl bg-violet-400/10 text-violet-300">
          <History size={20} />
        </div>
        <div className="flex-1">
          <div className="text-[15px] font-semibold text-slate-100">バージョンの記録</div>
          <div className="text-[12.5px] text-slate-400">
            要件書や設計書の確定、章の結果、仕上げ、修正項目、公開、ループの前後で、本をまるごと記録します。
          </div>
        </div>
      </div>
      {error && <p className="text-[12px] text-rose-400">{error}</p>}
      {backup && <BackupForm book={book} backup={backup} onChange={changeBackup} />}
      {entries && list.length === 0 && (
        <p className="text-[12.5px] text-slate-500">
          まだ記録はありません。ループを動かすか、控えの先を入れると記録が始まります。
        </p>
      )}
      {shown.length > 0 && (
        <ol aria-label="バージョンの記録" className="divide-y divide-white/5 rounded-xl border border-white/5">
          {shown.map((entry) => (
            <li key={entry.commit} className="flex items-baseline gap-3 px-3 py-2 text-[12.5px]">
              <span className="w-36 shrink-0 text-slate-500">{formatDateTime(entry.recorded_at)}</span>
              <span className="min-w-0 flex-1 text-slate-200">{entry.message}</span>
              <span className="shrink-0 text-[11.5px] text-slate-500">
                {entry.files_changed > 0 && `${entry.files_changed} ファイル・`}
                <span className="font-mono">{entry.short}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
      <div className="flex gap-2">
        {list.length > SHOWN_AT_FIRST && !olderLoaded && (
          <button type="button" className={QUIET_BUTTON} onClick={() => setShowAll(!showAll)}>
            {showAll ? "新しい記録だけにする" : `もっと見る（${list.length} 件）`}
          </button>
        )}
        {showAll && nextCursor && (
          <button type="button" disabled={loadingOlder} className={QUIET_BUTTON} onClick={() => void loadOlder()}>
            {loadingOlder ? "読んでいます…" : "さらに古い記録を読む"}
          </button>
        )}
      </div>
      {list.length > 0 && (
        <p className="text-[11.5px] text-slate-500">
          差分は、控えのリポジトリの GitHub で見られます（本のフォルダで <span className="font-mono">git log -p</span>{" "}
          でも見られます）。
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
  const [open, setOpen] = useState(!backup.remote_url);
  const [draft, setDraft] = useState(backup.remote_url);
  const [busy, setBusy] = useState<"save" | "push" | "create" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = async (kind: "save" | "push" | "create") => {
    setBusy(kind);
    setError(null);
    try {
      const value =
        kind === "save"
          ? await api.setBackupRemote(book.id, draft, backup.etag)
          : kind === "create"
            ? await api.createBackupRepository(book.id, backup.etag)
            : await api.pushBackup(book.id);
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
        <div className="flex items-center gap-3 rounded-xl border border-violet-400/20 bg-violet-400/5 p-3 text-[12.5px] text-slate-300">
          <div className="min-w-0 flex-1">
            {book.publish_slug ? (
              <>
                GitHub に非公開のリポジトリ <span className="font-mono">book-{book.publish_slug}</span>{" "}
                を作って控えの先にし、すぐに送ります。
              </>
            ) : (
              "公開用の名前（英語）を決めると、ここから GitHub に控えのリポジトリを作れます。名前は成果物のページの「公開する」で決めます。"
            )}
          </div>
          {book.publish_slug && (
            <button
              type="button"
              disabled={busy !== null}
              className="shrink-0 rounded-lg bg-violet-600 px-3 py-1.5 text-[12.5px] text-white disabled:opacity-50"
              onClick={() => void run("create")}
            >
              {busy === "create" ? "作っています…" : "控えのリポジトリを作る"}
            </button>
          )}
        </div>
      )}
      {open ? (
        <form
          className="space-y-2 rounded-xl border border-white/5 p-3"
          onSubmit={(event) => {
            event.preventDefault();
            void run("save");
          }}
        >
          <label className="flex items-center gap-2 text-[12.5px] text-slate-400">
            <span className="w-40 shrink-0">控えのリポジトリの URL</span>
            <input
              aria-label="控えのリポジトリの URL"
              className={INPUT}
              value={draft}
              disabled={busy !== null}
              placeholder="https://github.com/<あなた>/<本の名前>.git"
              onChange={(event) => setDraft(event.target.value)}
            />
          </label>
          <p className="text-[11.5px] text-slate-500">
            自分で作ったリポジトリを使うときは、GitHub で非公開のリポジトリを空のまま（README などを付けずに）作り、その
            URL
            を入れます。保存するとすぐに送ります。空にして保存すると、控えを送るのをやめます（記録は手元に残ります）。
          </p>
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy !== null || draft.trim() === backup.remote_url}
              className="rounded-lg bg-violet-600 px-3 py-1.5 text-[12.5px] text-white disabled:opacity-50"
            >
              {busy === "save" ? "送っています…" : "保存して送る"}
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
                やめる
              </button>
            )}
          </div>
        </form>
      ) : (
        <div className="flex items-center gap-3 text-[12.5px] text-slate-400">
          <div className="min-w-0 flex-1 space-y-0.5">
            <div className="truncate">
              控え：<span className="font-mono text-slate-300">{backup.remote_url}</span>
            </div>
            <div>
              {backup.unpushed === 0
                ? `すべて送りました（最後に送ったのは ${formatDateTime(backup.last_push_at)}）`
                : `まだ送っていない記録が ${backup.unpushed} 件あります`}
            </div>
          </div>
          {backup.unpushed > 0 && (
            <button type="button" disabled={busy !== null} className={QUIET_BUTTON} onClick={() => void run("push")}>
              {busy === "push" ? "送っています…" : "今すぐ送る"}
            </button>
          )}
          <button type="button" disabled={busy !== null} className={QUIET_BUTTON} onClick={() => setOpen(true)}>
            控えの先を変える
          </button>
        </div>
      )}
      {backup.last_error && (
        <p className="text-[12px] whitespace-pre-wrap text-amber-300">
          控えを送れませんでした（記録は手元に残っています。次に記録したときにまた送ります）：{backup.last_error}
        </p>
      )}
      {error && <p className="text-[12px] whitespace-pre-wrap text-rose-400">{error}</p>}
    </div>
  );
}
