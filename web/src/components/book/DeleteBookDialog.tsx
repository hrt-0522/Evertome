import { Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../../api/client";
import type { BookSummary } from "../../api/models";

/** 本を消す：本のフォルダを books/.trash/ に移す（消さないので、フォルダを戻せば元どおり）。
 *  間違えて押さないよう、本のフォルダ名を入れるまで移すボタンを押せない。 */
export function DeleteBookDialog({
  book,
  onClose,
  onDeleted,
}: {
  book: BookSummary["book"];
  onClose: () => void;
  onDeleted: () => void;
}) {
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const canDelete = typed === book.id && !busy;

  async function moveToTrash() {
    setBusy(true);
    setError(null);
    try {
      await api.deleteBook(book.id);
      onDeleted();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/60 p-4" onMouseDown={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-book-title"
        className="glass w-full max-w-lg rounded-2xl p-5"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="mb-4 flex items-center gap-2">
          <Trash2 size={18} className="text-rose-300" />
          <h2 id="delete-book-title" className="flex-1 text-[16px] font-semibold text-slate-100">
            本をごみ箱に移す
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="閉じる"
            className="rounded-md p-1 text-slate-400 hover:bg-white/10"
          >
            <X size={16} />
          </button>
        </div>
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (canDelete) void moveToTrash();
          }}
        >
          <p className="text-[13px] leading-relaxed text-slate-300">
            「{book.name}」を本の一覧から外し、本のフォルダを books/.trash/
            に移します。ファイルは消えません。戻すときは、そのフォルダを books/
            に戻します。動いている本は移せません（先に Stop で止めます）。
          </p>
          <label className="block">
            <span className="mb-1 block text-[12px] text-slate-400">
              確かめるため、本のフォルダ名（<span className="font-mono text-slate-200">{book.id}</span>
              ）を入れてください
            </span>
            <input
              autoFocus
              value={typed}
              onChange={(event) => setTyped(event.target.value)}
              className="w-full rounded-lg bg-white/5 px-3 py-2 font-mono text-[13px] text-slate-100 ring-1 ring-white/10 focus:ring-rose-400/50 focus:outline-none"
            />
          </label>
          {error && <div className="rounded-lg bg-rose-500/10 px-3 py-2 text-[12px] text-rose-200">{error}</div>}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg px-3 py-1.5 text-[13px] text-slate-300 hover:bg-white/10"
            >
              やめる
            </button>
            <button
              type="submit"
              disabled={!canDelete}
              className="rounded-lg bg-rose-500/90 px-4 py-1.5 text-[13px] font-medium text-white hover:bg-rose-400 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {busy ? "移しています…" : "ごみ箱に移す"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
