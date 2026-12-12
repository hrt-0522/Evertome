import { BookOpen, FileDown, type LucideIcon } from "lucide-react";
import type { BookSummary, ChapterStatus } from "../api/models";
import { EvaluationPanel } from "../components/book/EvaluationPanel";
import { Link } from "@tanstack/react-router";
import { SECTION_LABELS, releasesLink, siteHref } from "../lib/router";

const LATER: { icon: LucideIcon; title: string; body: string }[] = [
  { icon: FileDown, title: "PDF", body: "同じ HTML を印刷して、1 冊の PDF にします（仕上げで作ります）。" },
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
  const { book, writing } = summary;
  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="text-[22px] font-semibold text-slate-50">{SECTION_LABELS.outputs}</h1>
        <p className="mt-1 text-[13px] text-slate-400">
          {writing?.site
            ? "書き出した本を開けます。合格した章も、人はまだ読んでいません。"
            : "まだ章がありません。実行フェーズで章を書くと、ここから読めるようになります。"}{" "}
          外に出すのは
          <Link {...releasesLink(book.id)} className="text-cyan-300 underline">
            公開
          </Link>
          のページです。
        </p>
      </div>
      <div className="glass rounded-2xl p-5">
        <div className="flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-xl bg-cyan-400/10 text-cyan-300">
            <BookOpen size={20} />
          </div>
          <div className="flex-1">
            <div className="text-[15px] font-semibold text-slate-100">HTML で読む</div>
            <div className="text-[12.5px] text-slate-400">本のサイトを、そのままブラウザで開きます。</div>
          </div>
          {writing?.site && (
            <a
              href={siteHref(book.id)}
              target="_blank"
              rel="noreferrer"
              className="rounded-lg bg-cyan-400/90 px-3.5 py-1.5 text-[13px] font-semibold text-slate-950 hover:bg-cyan-300"
            >
              目次を開く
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
                    表紙の本文
                  </a>
                ) : (
                  <span className="text-slate-400">表紙の本文</span>
                )}
                <span className="text-muted-foreground mt-0.5 block text-[12px]">
                  {writing.cover.written
                    ? writing.cover.note || "目次のページに、本書の構成と読み方・全体像の図を載せています。"
                    : "まだありません。全章のあとに書きます。実行を終えた本は、修正項目の「章を書き直す」で表紙を選ぶと書きます。"}
                </span>
              </span>
              {writing.cover.written || writing.cover.attempts > 0 ? (
                <span className={`shrink-0 rounded-md px-1.5 py-0.5 text-[11px] ${STATUS_STYLE[writing.cover.status]}`}>
                  {writing.cover.status_label}
                  {writing.cover.attempts > 0 && `（試行 ${writing.cover.attempts}）`}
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
                    <span className="text-muted-foreground mt-0.5 block text-[12px]">{chapter.note}</span>
                  )}
                </span>
                <span className={`shrink-0 rounded-md px-1.5 py-0.5 text-[11px] ${STATUS_STYLE[chapter.status]}`}>
                  {chapter.status_label}
                  {chapter.attempts > 0 && `（試行 ${chapter.attempts}）`}
                </span>
              </li>
            ))}
          </ul>
        )}
        {writing?.conflicts && (
          <p className="mt-3 text-[12px] text-amber-300">
            台帳と矛盾して入れなかった決めごとがあります（本のフォルダの write/conflicts.md。仕上げで判断します）。
          </p>
        )}
      </div>
      <EvaluationPanel book={book} />
      <div className="grid gap-4 md:grid-cols-2">
        {LATER.map(({ icon: Icon, title, body }) => (
          <div key={title} className="border-border flex flex-col rounded-2xl border border-dashed p-5">
            <div className="text-muted-foreground mb-3 grid h-10 w-10 place-items-center rounded-xl bg-white/5">
              <Icon size={20} />
            </div>
            <div className="text-[15px] font-semibold text-slate-300">{title}</div>
            <p className="text-muted-foreground mt-1 text-[12.5px] leading-relaxed">{body}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
