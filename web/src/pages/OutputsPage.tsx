import { chapterStatusName, noteText } from "../i18n/vocab";
import { useTranslation } from "react-i18next";
import { i18n } from "../i18n";
import { BookOpen, FileDown, type LucideIcon } from "lucide-react";
import type { BookSummary, ChapterStatus } from "../api/models";
import { EvaluationPanel } from "../components/book/EvaluationPanel";
import { Link } from "@tanstack/react-router";
import { SECTION_LABELS, releasesLink, siteHref } from "../lib/router";

const LATER: { icon: LucideIcon; title: string; body: () => string }[] = [
  { icon: FileDown, title: "PDF", body: () => i18n.t("outputs.pdf") },
];

const STATUS_STYLE: Record<ChapterStatus, string> = {
  passed: "bg-lime-400/10 text-lime-300",
  needs_human: "bg-amber-400/10 text-amber-300",
  todo: "bg-white/5 text-slate-400",
};

/**
 * 成果物：書き出した本（site/）を読むことと、機械の採点。章は検査に合格すると「合格」になる。人はまだ読んでいない。
 * 公開とバージョンの記録は「公開」のページ（#360）。
 */
export function OutputsPage({ summary }: { summary: BookSummary }) {
  const { t } = useTranslation();
  const { book, writing } = summary;
  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="text-[22px] font-semibold text-slate-50">{SECTION_LABELS.outputs}</h1>
        <p className="mt-1 text-[13px] text-slate-400">
          {writing?.site ? t("outputs.ready") : t("outputs.none")} {t("outputs.publishBefore")}{" "}
          <Link {...releasesLink(book.id)} className="text-cyan-300 underline">
            {SECTION_LABELS.releases}
          </Link>
          {t("outputs.publishAfter")}
        </p>
      </div>
      <div className="glass rounded-2xl p-5">
        <div className="flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-xl bg-cyan-400/10 text-cyan-300">
            <BookOpen size={20} />
          </div>
          <div className="flex-1">
            <div className="text-[15px] font-semibold text-slate-100">{t("outputs.html")}</div>
            <div className="text-[12.5px] text-slate-400">{t("outputs.htmlAbout")}</div>
          </div>
          {writing?.site && (
            <a
              href={siteHref(book.id)}
              target="_blank"
              rel="noreferrer"
              className="rounded-lg bg-cyan-400/90 px-3.5 py-1.5 text-[13px] font-semibold text-slate-950 hover:bg-cyan-300"
            >
              {t("outputs.openToc")}
            </a>
          )}
        </div>
        {writing && (
          <ul className="mt-4 divide-y divide-white/5">
            <li className="flex items-start gap-3 py-2 text-[13px]">
              <span className="text-muted-foreground w-12 shrink-0 font-mono">index</span>
              <span className="flex-1">
                {writing.cover.written && writing.site ? (
                  <a
                    href={siteHref(book.id)}
                    target="_blank"
                    rel="noreferrer"
                    className="text-slate-100 underline decoration-white/20 hover:decoration-cyan-300"
                  >
                    {t("outputs.cover")}
                  </a>
                ) : (
                  <span className="text-slate-400">{t("outputs.cover")}</span>
                )}
                <span className="text-muted-foreground mt-0.5 block text-[12px]">
                  {writing.cover.written
                    ? (writing.cover.note && noteText(writing.cover)) || t("outputs.coverNote")
                    : t("outputs.noCover")}
                </span>
              </span>
              {writing.cover.written || writing.cover.attempts > 0 ? (
                <span className={`shrink-0 rounded-md px-1.5 py-0.5 text-[11px] ${STATUS_STYLE[writing.cover.status]}`}>
                  {chapterStatusName(writing.cover.status, [])}
                  {writing.cover.attempts > 0 && t("outputs.attempts", { count: writing.cover.attempts })}
                </span>
              ) : null}
            </li>
            {writing.chapters.map((chapter) => (
              <li key={chapter.id} className="flex items-start gap-3 py-2 text-[13px]">
                <span className="text-muted-foreground w-12 shrink-0 font-mono">{chapter.id}</span>
                <span className="flex-1">
                  {chapter.page ? (
                    <a
                      href={siteHref(book.id, `chapters/${chapter.id}.html`)}
                      target="_blank"
                      rel="noreferrer"
                      className="text-slate-100 underline decoration-white/20 hover:decoration-cyan-300"
                    >
                      {chapter.title}
                    </a>
                  ) : (
                    <span className="text-slate-400">{chapter.title}</span>
                  )}
                  {chapter.note && chapter.status !== "todo" && (
                    <span className="text-muted-foreground mt-0.5 block text-[12px]">{noteText(chapter)}</span>
                  )}
                </span>
                <span className={`shrink-0 rounded-md px-1.5 py-0.5 text-[11px] ${STATUS_STYLE[chapter.status]}`}>
                  {chapterStatusName(chapter.status, chapter.waiting_for)}
                  {chapter.attempts > 0 && t("outputs.attempts", { count: chapter.attempts })}
                </span>
              </li>
            ))}
          </ul>
        )}
        {writing?.conflicts && <p className="mt-3 text-[12px] text-amber-300">{t("outputs.conflicts")}</p>}
      </div>
      <EvaluationPanel book={book} />
      <div className="grid gap-4 md:grid-cols-2">
        {LATER.map(({ icon: Icon, title, body }) => (
          <div key={title} className="border-border flex flex-col rounded-2xl border border-dashed p-5">
            <div className="text-muted-foreground mb-3 grid h-10 w-10 place-items-center rounded-xl bg-white/5">
              <Icon size={20} />
            </div>
            <div className="text-[15px] font-semibold text-slate-300">{title}</div>
            <p className="text-muted-foreground mt-1 text-[12.5px] leading-relaxed">{body()}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
