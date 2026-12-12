import { FileText, RefreshCw } from "lucide-react";
import {
  Children,
  isValidElement,
  useCallback,
  useEffect,
  useMemo,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { api } from "../api/client";
import type { DomainDocument } from "../api/types";
import { EmptyState } from "../components/ui/EmptyState";
import { type PaneWidthRule, ResizeHandle, usePaneWidth } from "../components/ui/ResizeHandle";
import { formatDateTime } from "../lib/format";
import { Link } from "@tanstack/react-router";
import { documentsLink } from "../lib/router";

/** 見出しの文字から、目次のリンク先にする ID を作る（日本語はそのまま使う）。 */
function slug(text: string): string {
  return `h-${text
    .trim()
    .replace(/[\s　]+/g, "-")
    .replace(/[^\p{L}\p{N}-]/gu, "")}`;
}

function textOf(children: ReactNode): string {
  return Children.toArray(children)
    .map((child) =>
      typeof child === "string" || typeof child === "number"
        ? String(child)
        : isValidElement(child)
          ? textOf((child.props as { children?: ReactNode }).children)
          : "",
    )
    .join("");
}

interface Heading {
  level: 2 | 3;
  text: string;
  id: string;
}

function headingsOf(markdown: string): Heading[] {
  const result: Heading[] = [];
  let inCode = false;
  for (const line of markdown.split("\n")) {
    if (line.startsWith("```")) inCode = !inCode;
    if (inCode) continue;
    const match = /^(##|###)\s+(.+)$/.exec(line);
    if (match) {
      const text = match[2].replace(/\*\*/g, "").trim();
      result.push({ level: match[1].length as 2 | 3, text, id: slug(text) });
    }
  }
  return result;
}

const components: Components = {
  h1: ({ children }) => <h1 className="mb-3 text-[24px] leading-snug font-semibold text-slate-50">{children}</h1>,
  h2: ({ children }) => (
    <h2
      id={slug(textOf(children))}
      className="mt-10 mb-3 scroll-mt-6 border-b border-white/10 pb-2 text-[19px] font-semibold text-slate-50"
    >
      {children}
    </h2>
  ),
  h3: ({ children }) => (
    <h3 id={slug(textOf(children))} className="mt-7 mb-2 scroll-mt-6 text-[16px] font-semibold text-cyan-100">
      {children}
    </h3>
  ),
  p: ({ children }) => <p className="my-2 leading-relaxed">{children}</p>,
  ul: ({ children }) => <ul className="my-2 list-disc space-y-1 pl-5 marker:text-slate-500">{children}</ul>,
  ol: ({ children }) => <ol className="my-2 list-decimal space-y-1 pl-5 marker:text-slate-500">{children}</ol>,
  strong: ({ children }) => <strong className="font-semibold text-slate-50">{children}</strong>,
  em: ({ children }) => <em className="text-slate-500 not-italic">{children}</em>,
  a: ({ children, href }) => (
    <a href={href} target="_blank" rel="noreferrer" className="text-cyan-300 underline-offset-2 hover:underline">
      {children}
    </a>
  ),
  code: ({ children }) => <code className="rounded bg-white/10 px-1 py-0.5 font-mono text-[12px]">{children}</code>,
  table: ({ children }) => (
    <div className="my-3 overflow-x-auto rounded-lg ring-1 ring-white/10">
      <table className="w-full border-collapse text-[13px]">{children}</table>
    </div>
  ),
  th: ({ children }) => <th className="bg-white/5 px-3 py-2 text-left font-medium text-slate-300">{children}</th>,
  td: ({ children }) => <td className="border-t border-white/5 px-3 py-1.5 align-top">{children}</td>,
};

/** 計画フェーズの設計書・決めきれなかったこと・計画レビューを、文書として読む。左は目次。 */
const TOC_WIDTH: PaneWidthRule = {
  storageKey: "textbook-creator.docs.toc.width",
  defaultWidth: 220,
  minWidth: 160,
  maxWidth: 480,
  maxScreenFraction: 0.4,
};

export function DocumentsPage({ bookId, docId }: { bookId: string; docId: string | null }) {
  const [documents, setDocuments] = useState<DomainDocument[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api
      .documents(bookId)
      .then((value) => {
        setDocuments(value);
        setError(null);
      })
      .catch((caught) => setError(String(caught)));
  }, [bookId]);

  useEffect(load, [load]);

  const current = documents?.find((item) => item.id === docId) ?? documents?.[0];
  const [tocWidth, setTocWidth] = usePaneWidth(TOC_WIDTH);
  const headings = useMemo(() => (current ? headingsOf(current.markdown) : []), [current]);

  if (error) return <EmptyState title="設計書を読めませんでした">{error}</EmptyState>;
  if (!documents) return <div className="text-[13px] text-slate-500">読み込み中…</div>;
  if (!current) {
    return <EmptyState title="まだ設計書がありません">計画が進むと、ここに設計書が出ます。</EmptyState>;
  }

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-4 flex flex-wrap items-center gap-2">
        {documents.map((item) => (
          <Link
            key={item.id}
            {...documentsLink(bookId, item.id)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[13px] ring-1 transition ${
              item.id === current.id
                ? "bg-cyan-400/15 text-cyan-100 ring-cyan-400/40"
                : "bg-white/[0.03] text-slate-300 ring-white/10 hover:bg-white/[0.07]"
            }`}
          >
            <FileText size={13} /> {item.title}
          </Link>
        ))}
        <button
          type="button"
          onClick={load}
          className="ml-auto inline-flex items-center gap-1.5 rounded-lg bg-white/5 px-3 py-1.5 text-[12px] text-slate-300 hover:bg-white/10"
        >
          <RefreshCw size={13} /> 読み直す
        </button>
      </div>
      <div
        style={{ "--toc-width": `${tocWidth}px` } as CSSProperties}
        className="grid gap-6 lg:grid-cols-[min(var(--toc-width),40%)_minmax(0,1fr)]"
      >
        <nav className="relative hidden lg:block">
          <ResizeHandle
            rule={TOC_WIDTH}
            width={tocWidth}
            onResize={setTocWidth}
            side="right"
            label="目次の幅を変える"
            inGap
          />
          <div className="sticky top-6 max-h-[calc(100vh-48px)] overflow-y-auto pr-2 text-[12px]">
            <div className="mb-2 text-[11px] font-medium text-slate-500">目次</div>
            <ul className="space-y-0.5">
              {headings.map((heading, index) => (
                <li key={`${heading.id}-${index}`}>
                  <a
                    href={`#${heading.id}`}
                    onClick={(event) => {
                      event.preventDefault();
                      document.getElementById(heading.id)?.scrollIntoView({ behavior: "smooth", block: "start" });
                    }}
                    className={`block truncate rounded px-2 py-1 hover:bg-white/5 hover:text-cyan-200 ${
                      heading.level === 2 ? "font-medium text-slate-300" : "pl-4 text-slate-500"
                    }`}
                    title={heading.text}
                  >
                    {heading.text}
                  </a>
                </li>
              ))}
            </ul>
          </div>
        </nav>
        <article className="glass min-w-0 rounded-2xl px-8 py-7 text-[14px] text-slate-200">
          {current.updated_at && (
            <div className="mb-3 text-[11px] text-slate-500">更新 {formatDateTime(current.updated_at)}</div>
          )}
          <Markdown remarkPlugins={[remarkGfm]} components={components}>
            {current.markdown}
          </Markdown>
        </article>
      </div>
    </div>
  );
}
