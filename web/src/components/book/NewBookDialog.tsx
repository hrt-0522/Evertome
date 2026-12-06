import { FlaskConical, FolderPlus, X } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../../api/client";
import { bookHref } from "../../lib/router";

/** サーバーの folder_name と同じ決まり（パスに使えない文字と空白だけを _ にする）。 */
function folderName(name: string): string {
  const slug = name
    .trim()
    .replace(/[\\/:*?"<>|\s#%]+/g, "_")
    .replace(/^[_.]+|[_.]+$/g, "");
  return slug.slice(0, 64) || "book";
}

/** サーバーの公開用の名前の決まり（domain/publishing.py の SLUG_PATTERN）。 */
const SLUG_PATTERN = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;

/**
 * 新しい本：題と英語の名前を決めると、books/ の下にその本のフォルダを作る。
 * 英語の名前は公開用の名前（URL）になり、GitHub に控えのリポジトリ book-<名前> も作る（#100）。
 * 作ったら要件定義へ進む。控えのリポジトリを作れなかったときは、理由を見せてから進む。
 */
export function NewBookDialog({ onClose }: { onClose: () => void }) {
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [simulate, setSimulate] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // 本は作れたが、控えのリポジトリを作れなかったとき：その理由と、作った本
  const [backupError, setBackupError] = useState<{ bookId: string; message: string } | null>(null);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const slugText = slug.trim();
  const slugValid = SLUG_PATTERN.test(slugText);
  const canCreate = name.trim() !== "" && (simulate ? slugText === "" || slugValid : slugValid) && !busy;

  const openIntake = (bookId: string) => {
    window.location.hash = bookHref(bookId, "intake").replace(/^#/, "");
    onClose();
  };

  async function create() {
    setBusy(true);
    setError(null);
    try {
      const summary = await api.createBook({ name: name.trim(), slug: slugText, simulate });
      if (summary.backup_error) setBackupError({ bookId: summary.book.id, message: summary.backup_error });
      else openIntake(summary.book.id);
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
        aria-labelledby="new-book-title"
        className="glass w-full max-w-lg rounded-2xl p-5"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="mb-4 flex items-center gap-2">
          <FolderPlus size={18} className="text-cyan-300" />
          <h2 id="new-book-title" className="flex-1 text-[16px] font-semibold text-slate-100">
            新しい本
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
        {backupError ? (
          <div className="space-y-4">
            <div className="rounded-lg bg-amber-400/10 px-3 py-2 text-[12.5px] whitespace-pre-wrap text-amber-200">
              本は作りましたが、控えのリポジトリを作れませんでした：{backupError.message}
            </div>
            <p className="text-[12px] text-slate-400">
              直したあと、成果物のページの「版の記録」から「控えのリポジトリを作る」でもう一度作れます。
            </p>
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => openIntake(backupError.bookId)}
                className="rounded-lg bg-cyan-400/90 px-4 py-1.5 text-[13px] font-medium text-slate-950 hover:bg-cyan-300"
              >
                要件定義へ進む
              </button>
            </div>
          </div>
        ) : (
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              if (canCreate) void create();
            }}
          >
            <label className="block">
              <span className="mb-1 block text-[12px] text-slate-400">題（仮でよい。要件定義で変えられます）</span>
              <input
                autoFocus
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="例：DevOps 入門"
                className="w-full rounded-lg bg-white/5 px-3 py-2 text-[13px] text-slate-100 ring-1 ring-white/10 placeholder:text-slate-600 focus:ring-cyan-400/50 focus:outline-none"
              />
              {name.trim() && (
                <span className="mt-1 block font-mono text-[11px] text-slate-500">
                  books/{folderName(name)}/ に作ります
                </span>
              )}
            </label>
            <label className="block">
              <span className="mb-1 block text-[12px] text-slate-400">
                英語の名前（公開用の名前。英小文字・数字・ハイフン）
              </span>
              <input
                value={slug}
                onChange={(event) => setSlug(event.target.value)}
                placeholder="例：devops"
                aria-label="英語の名前"
                className="w-full rounded-lg bg-white/5 px-3 py-2 font-mono text-[13px] text-slate-100 ring-1 ring-white/10 placeholder:text-slate-600 focus:ring-cyan-400/50 focus:outline-none"
              />
              <span className="mt-1 block text-[11px] text-slate-500">
                {slugText && !slugValid
                  ? "英小文字・数字・ハイフンで 63 文字までにしてください（端はハイフンにしない）。"
                  : simulate
                    ? "作り物の本は、なくてもかまいません。控えのリポジトリは作りません。"
                    : `公開した本の URL のフォルダ名になり、GitHub に非公開の控えのリポジトリ book-${slugText || "<名前>"} を作ります。`}
              </span>
            </label>
            <label className="flex items-start gap-2 text-[13px] text-slate-300">
              <input
                type="checkbox"
                checked={simulate}
                onChange={(event) => setSimulate(event.target.checked)}
                className="mt-0.5 accent-amber-400"
              />
              <span>
                <span className="inline-flex items-center gap-1">
                  <FlaskConical size={12} className="text-amber-300" /> 作り物で動かす
                </span>
                <span className="block text-[12px] text-slate-500">利用枠を使わず、画面と流れだけを試します。</span>
              </span>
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
                disabled={!canCreate}
                className="rounded-lg bg-cyan-400/90 px-4 py-1.5 text-[13px] font-medium text-slate-950 hover:bg-cyan-300 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {busy ? "作っています…" : "作って要件定義へ"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
