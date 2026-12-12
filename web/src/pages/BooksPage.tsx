import { ArrowRight, BookOpen, FlaskConical, Plus, RefreshCw } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useState } from "react";
import { useAgentLogin, useBooks } from "../api/hooks";
import type { BookSummary } from "../api/models";
import { NewBookDialog } from "../components/book/NewBookDialog";
import { Alert, AlertDescription } from "../components/ui/alert";
import { StatusBadge } from "../components/ui/StatusBadge";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDateTime } from "../lib/format";
import { Link } from "@tanstack/react-router";
import { SHELL_LABELS, bookLink, settingsLink } from "../lib/router";

export function BooksPage() {
  const { t } = useTranslation();
  const { data: books, error, reload: load } = useBooks();
  const [creating, setCreating] = useState(false);

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5 flex items-end justify-between">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">{SHELL_LABELS.books}</h1>
          <p className="text-muted-foreground text-[13px]">{t("books.about")}</p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={load}
            className="inline-flex items-center gap-1.5 rounded-lg bg-white/5 px-3 py-1.5 text-[12px] text-slate-300 hover:bg-white/10"
          >
            <RefreshCw size={13} /> {t("books.reload")}
          </button>
          <button
            type="button"
            onClick={() => setCreating(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-400/90 px-3 py-1.5 text-[12px] font-medium text-slate-950 hover:bg-cyan-300"
          >
            <Plus size={13} /> {t("books.newBook")}
          </button>
        </div>
      </div>
      <LoginNotice />
      {error && <div className="mb-4 rounded-lg bg-rose-500/10 px-3 py-2 text-[12px] text-rose-200">{error}</div>}
      {books === null && !error && (
        <div className="text-muted-foreground py-10 text-center text-[13px]" role="status">
          {t("books.loading")}
        </div>
      )}
      {books && books.length === 0 && <EmptyState title={t("books.empty")}>{t("books.emptyHint")}</EmptyState>}
      {creating && (
        <NewBookDialog
          onClose={() => {
            setCreating(false);
            load();
          }}
        />
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {books?.map((summary) => (
          <ProjectCard key={summary.book.id} summary={summary} />
        ))}
      </div>
    </div>
  );
}

/**
 * エージェントのログインが使えないときだけ、全体の設定へ案内する（ログインの欄は /settings。#360）。
 * 使えるあいだは何も出さない。
 */
function LoginNotice() {
  const { t } = useTranslation();
  const { data: login } = useAgentLogin();
  if (!login || login.state === "ok") return null;
  return (
    <Alert role="status" className="mb-5" data-login-notice={login.state}>
      <AlertDescription>
        {t(`books.login.${login.state}`)}{" "}
        <Link {...settingsLink()} className="text-cyan-300 underline">
          {SHELL_LABELS.settings}
        </Link>
        {t("books.login.after")}
      </AlertDescription>
    </Alert>
  );
}

function ProjectCard({ summary }: { summary: BookSummary }) {
  const { t } = useTranslation();
  const { book, status } = summary;
  const latest = status?.latest_run;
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
                  <FlaskConical size={10} /> {t("books.simulated")}
                </span>
              )}
            </div>
            <div className="text-muted-foreground truncate text-[12px]">{book.id}</div>
          </div>
          <ArrowRight size={16} className="text-muted-foreground mt-1 group-hover:text-cyan-300" />
        </div>
        {summary.error ? (
          <div className="text-[12px] text-rose-300">{summary.error}</div>
        ) : (
          <div className="flex flex-wrap items-center gap-2 text-[12px] text-slate-400">
            <span className={`h-2 w-2 rounded-full ${status?.alive ? "blink bg-cyan-300" : "bg-slate-600"}`} />
            {status?.alive ? t("books.alive") : t("books.stopped")}
            {latest && <StatusBadge status={latest.status} />}
            {latest && (
              <span className="text-muted-foreground">
                {t("books.updated", { time: formatDateTime(latest.updated_at) })}
              </span>
            )}
            {!latest && <span className="text-muted-foreground">{t("books.startWithRequirements")}</span>}
          </div>
        )}
      </Link>
    </div>
  );
}
