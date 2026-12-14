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
  passed: "bg-success/10 text-success",
  needs_human: "bg-warning/10 text-warning",
  todo: "bg-muted text-muted-foreground",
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
        <h1 className="text-foreground text-[22px] font-semibold">{SECTION_LABELS.outputs}</h1>
        <p className="text-muted-foreground mt-1 text-[13px]">
          {writing?.site ? t("outputs.ready") : t("outputs.none")} {t("outputs.publishBefore")}{" "}
          <Link {...releasesLink(book.id)} className="text-primary underline">
            {SECTION_LABELS.releases}
          </Link>
          {t("outputs.publishAfter")}
        </p>
      </div>
      <div className="glass rounded-2xl p-5">
        <div className="flex items-center gap-3">
          <div className="bg-primary/10 text-primary grid h-10 w-10 place-items-center rounded-xl">
            <BookOpen size={20} />
          </div>
          <div className="flex-1">
            <div className="text-foreground text-[15px] font-semibold">{t("outputs.html")}</div>
            <div className="text-muted-foreground text-[12.5px]">{t("outputs.htmlAbout")}</div>
          </div>
          {writing?.site && (
            <a
              href={siteHref(book.id)}
              target="_blank"
              rel="noreferrer"
              className="bg-primary/90 text-primary-foreground hover:bg-primary rounded-lg px-3.5 py-1.5 text-[13px] font-semibold"
            >
              {t("outputs.openToc")}
            </a>
          )}
        </div>
        {writing && (
          <ul className="divide-border mt-4 divide-y">
            <li className="flex items-start gap-3 py-2 text-[13px]">
              <span className="text-muted-foreground w-12 shrink-0 font-mono">index</span>
              <span className="flex-1">
                {writing.cover.written && writing.site ? (
                  <a
                    href={siteHref(book.id)}
                    target="_blank"
                    rel="noreferrer"
                    className="text-foreground decoration-foreground/20 hover:decoration-primary underline"
                  >
                    {t("outputs.cover")}
                  </a>
                ) : (
                  <span className="text-muted-foreground">{t("outputs.cover")}</span>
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
                      className="text-foreground decoration-foreground/20 hover:decoration-primary underline"
                    >
                      {chapter.title}
                    </a>
                  ) : (
                    <span className="text-muted-foreground">{chapter.title}</span>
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
        {writing?.conflicts && <p className="text-warning mt-3 text-[12px]">{t("outputs.conflicts")}</p>}
      </div>
      <EvaluationPanel book={book} />
      <div className="grid gap-4 md:grid-cols-2">
        {LATER.map(({ icon: Icon, title, body }) => (
          <div key={title} className="border-border flex flex-col rounded-2xl border border-dashed p-5">
            <div className="text-muted-foreground bg-muted mb-3 grid h-10 w-10 place-items-center rounded-xl">
              <Icon size={20} />
            </div>
            <div className="text-foreground text-[15px] font-semibold">{title}</div>
            <p className="text-muted-foreground mt-1 text-[12.5px] leading-relaxed">{body()}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
