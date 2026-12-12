import { ArrowRight, BookOpen, FlaskConical, Plus, RefreshCw, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { BookSummary } from "../api/types";
import { DeleteBookDialog } from "../components/book/DeleteBookDialog";
import { NewBookDialog } from "../components/book/NewBookDialog";
import { LoginPanel } from "../components/layout/LoginPanel";
import { StatusBadge } from "../components/ui/Badge";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDateTime } from "../lib/format";
import { Link } from "@tanstack/react-router";
import { bookLink } from "../lib/router";
import { useReloadOn } from "../api/useEvents";

export function BooksPage() {
  const [books, setProjects] = useState<BookSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [deleting, setDeleting] = useState<BookSummary["book"] | null>(null);

  const load = useCallback(() => {
    api
      .books()
      .then((value) => {
        setProjects(value);
        setError(null);
      })
      .catch((caught) => setError(String(caught)));
  }, []);

  useEffect(() => {
    load();
  }, [load]);
  useReloadOn({ types: ["book.updated", "loop.changed", "run.updated", "versions.updated"] }, load);

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5 flex items-end justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">本の一覧</h1>
          <p className="text-[13px] text-slate-500">本ごとに、要件定義・Start と Stop・実行の様子を見られます。</p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={load}
            className="inline-flex items-center gap-1.5 rounded-lg bg-white/5 px-3 py-1.5 text-[12px] text-slate-300 hover:bg-white/10"
          >
            <RefreshCw size={13} /> 読み直す
          </button>
          <button
            type="button"
            onClick={() => setCreating(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-400/90 px-3 py-1.5 text-[12px] font-medium text-slate-950 hover:bg-cyan-300"
          >
            <Plus size={13} /> 新しい本
          </button>
        </div>
      </div>
      <LoginPanel />
      {error && <div className="mb-4 rounded-lg bg-rose-500/10 px-3 py-2 text-[12px] text-rose-200">{error}</div>}
      {books === null && !error && (
        <div className="py-10 text-center text-[13px] text-slate-500" role="status">
          本の一覧を読み込んでいます…
        </div>
      )}
      {books && books.length === 0 && (
        <EmptyState title="まだ本が登録されていません">
          右上の「新しい本」から作れます。本は textbook_creator の books/ の下に、1 冊 1 フォルダで置かれます。
        </EmptyState>
      )}
      {creating && (
        <NewBookDialog
          onClose={() => {
            setCreating(false);
            load();
          }}
        />
      )}
      {deleting && (
        <DeleteBookDialog
          book={deleting}
          onClose={() => setDeleting(null)}
          onDeleted={() => {
            setDeleting(null);
            load();
          }}
        />
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {books?.map((summary) => (
          <ProjectCard key={summary.book.id} summary={summary} onDelete={() => setDeleting(summary.book)} />
        ))}
      </div>
    </div>
  );
}

function ProjectCard({ summary, onDelete }: { summary: BookSummary; onDelete: () => void }) {
  const { book, status } = summary;
  const latest = status?.latest_run;
  // 消すボタンはリンクの外に置く（リンクの中のボタンは、押すと本のページに移ってしまう）
  return (
    <div data-book-card className="glass group relative rounded-2xl transition hover:ring-1 hover:ring-cyan-400/30">
      <Link {...bookLink(book.id)} className="flex flex-col gap-3 p-4">
        <div className="flex items-start gap-3">
          <div className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-violet-400/10 text-violet-300">
            <BookOpen size={18} />
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <div className="truncate text-[15px] font-semibold text-slate-100">{book.name}</div>
              {book.simulate && (
                <span className="inline-flex shrink-0 items-center gap-1 rounded-md bg-amber-400/10 px-1.5 py-0.5 text-[10px] whitespace-nowrap text-amber-200">
                  <FlaskConical size={10} /> 作り物
                </span>
              )}
            </div>
            <div className="truncate text-[12px] text-slate-500">{book.id}</div>
          </div>
          <ArrowRight size={16} className="mt-1 text-slate-600 group-hover:text-cyan-300" />
        </div>
        {summary.error ? (
          <div className="pr-16 text-[12px] text-rose-300">{summary.error}</div>
        ) : (
          <div className="flex flex-wrap items-center gap-2 pr-16 text-[12px] text-slate-400">
            <span className={`h-2 w-2 rounded-full ${status?.alive ? "blink bg-cyan-300" : "bg-slate-600"}`} />
            {status?.alive ? "動いています" : "止まっています"}
            {latest && <StatusBadge status={latest.status} />}
            {latest && <span className="text-slate-500">更新 {formatDateTime(latest.updated_at)}</span>}
            {!latest && <span className="text-slate-500">要件定義から始めます</span>}
          </div>
        )}
      </Link>
      <button
        type="button"
        onClick={onDelete}
        title="本をごみ箱に移す"
        className="absolute right-3 bottom-3 inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-slate-500 hover:bg-rose-500/10 hover:text-rose-200"
      >
        <Trash2 size={12} /> 消す
      </button>
    </div>
  );
}
