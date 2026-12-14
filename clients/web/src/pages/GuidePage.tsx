import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { BookOpen } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { documentComponents, headingsOf, textOf } from "../components/document/DocumentMarkdown";
import { EmptyState } from "../components/ui/EmptyState";
import { GUIDE_INDEX, MANUAL_FILES, guideAnchor, guideImageSource, guideLinkTarget, markAlerts } from "../lib/guide";
import { guideLink } from "../lib/router";

async function readPage(page: string): Promise<string> {
  const response = await fetch(`${MANUAL_FILES}/${page}.md`, { cache: "no-store" });
  if (!response.ok) throw new Error(`${response.status}`);
  return response.text();
}

/** 図（mermaid）。描く道具は大きいので、図のあるページを開いたときだけ読み込む */
function Diagram({ source }: { source: string }) {
  const { t } = useTranslation();
  const box = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let cancelled = false;
    void import("mermaid")
      .then(async ({ default: mermaid }) => {
        mermaid.initialize({ startOnLoad: false, theme: "dark", securityLevel: "strict" });
        const id = `guide-diagram-${Math.random().toString(36).slice(2)}`;
        const { svg } = await mermaid.render(id, source);
        if (!cancelled && box.current) box.current.innerHTML = svg;
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [source]);
  if (failed) {
    return (
      <div className="my-3">
        <p className="text-muted-foreground text-[12px]">{t("guide.diagramFailed")}</p>
        <pre className="overflow-x-auto rounded-lg bg-black/30 p-3 font-mono text-[12px]">{source}</pre>
      </div>
    );
  }
  return <div ref={box} role="img" aria-label={source.split("\n")[0]} className="my-4 flex justify-center" />;
}

function guideComponents(page: string): Components {
  const base = documentComponents(guideAnchor);
  return {
    ...base,
    a: ({ children, href }) => {
      const target = guideLinkTarget(page, href ?? "");
      const className = "text-cyan-300 underline-offset-2 hover:underline";
      if (target.kind === "guide") {
        return (
          <Link {...guideLink(target.page, target.hash || undefined)} className={className}>
            {children}
          </Link>
        );
      }
      if (target.kind === "anchor") {
        return (
          <a
            href={`#${target.hash}`}
            onClick={(event) => {
              event.preventDefault();
              document.getElementById(target.hash)?.scrollIntoView({ behavior: "smooth", block: "start" });
            }}
            className={className}
          >
            {children}
          </a>
        );
      }
      return (
        <a href={target.href} target="_blank" rel="noreferrer" className={className}>
          {children}
        </a>
      );
    },
    img: ({ src, alt }) => (
      <img
        src={guideImageSource(page, typeof src === "string" ? src : "")}
        alt={alt ?? ""}
        loading="lazy"
        className="my-4 w-full rounded-lg ring-1 ring-white/10"
      />
    ),
    blockquote: ({ children }) => (
      <blockquote className="my-3 rounded-lg border-l-2 border-cyan-400/60 bg-cyan-400/5 px-4 py-1">
        {children}
      </blockquote>
    ),
    pre: ({ children }) => <>{children}</>,
    code: ({ className, children }) => {
      const language = /language-(\w+)/.exec(className ?? "")?.[1];
      const text = textOf(children as ReactNode).replace(/\n$/, "");
      if (language === "mermaid") return <Diagram source={text} />;
      if (language || text.includes("\n")) {
        return (
          <pre className="my-3 overflow-x-auto rounded-lg bg-black/30 p-3 font-mono text-[12px] leading-relaxed">
            <code>{text}</code>
          </pre>
        );
      }
      return <code className="rounded bg-white/10 px-1 py-0.5 font-mono text-[12px]">{children}</code>;
    },
  };
}

/** ユーザーガイド：同梱の使い方（Markdown）を画面で読む（#487、ADR 0089）。正本は Markdown 1 つ */
export function GuidePage({ page }: { page: string }) {
  const { t, i18n } = useTranslation();
  const { data, error } = useQuery({ queryKey: ["guide", page], queryFn: () => readPage(page) });
  const markdown = useMemo(
    () =>
      data
        ? markAlerts(data, {
            note: t("guide.alert.note"),
            tip: t("guide.alert.tip"),
            important: t("guide.alert.important"),
            warning: t("guide.alert.warning"),
            caution: t("guide.alert.caution"),
          })
        : "",
    [data, t],
  );
  const headings = useMemo(() => headingsOf(markdown, guideAnchor), [markdown]);
  const components = useMemo(() => guideComponents(page), [page]);

  // 別のページの見出しから来たときは、その見出しまで送る
  useEffect(() => {
    if (!markdown) return;
    const hash = decodeURIComponent(window.location.hash.slice(1));
    if (hash) document.getElementById(hash)?.scrollIntoView({ block: "start" });
    else window.scrollTo({ top: 0 });
  }, [markdown]);

  if (error) {
    return (
      <EmptyState title={t("guide.failed")}>
        <Link {...guideLink()} className="text-cyan-300 hover:underline">
          {t("guide.back")}
        </Link>
      </EmptyState>
    );
  }
  if (!data) return <div className="text-muted-foreground text-[13px]">{t("common.loading")}</div>;

  return (
    <div className="mx-auto grid max-w-6xl gap-6 lg:grid-cols-[minmax(0,1fr)_220px]">
      <article className="glass min-w-0 rounded-2xl px-8 py-7 text-[14px] text-slate-200">
        {i18n.language.startsWith("en") && (
          <p className="mb-4 rounded-lg bg-white/5 px-3 py-2 text-[12px] text-slate-300">{t("guide.japaneseOnly")}</p>
        )}
        {page !== GUIDE_INDEX && (
          <Link
            {...guideLink()}
            className="text-muted-foreground mb-4 inline-flex items-center gap-1.5 text-[12px] hover:text-cyan-200"
          >
            <BookOpen size={13} /> {t("guide.back")}
          </Link>
        )}
        <Markdown remarkPlugins={[remarkGfm]} components={components}>
          {markdown}
        </Markdown>
      </article>
      {headings.length > 0 && (
        <nav aria-label={t("guide.toc")} className="hidden lg:block">
          <div className="sticky top-6 max-h-[calc(100vh-48px)] overflow-y-auto text-[12px]">
            <div className="text-muted-foreground mb-2 text-[11px] font-medium">{t("guide.toc")}</div>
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
                      heading.level === 2 ? "font-medium text-slate-300" : "text-muted-foreground pl-4"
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
      )}
    </div>
  );
}
