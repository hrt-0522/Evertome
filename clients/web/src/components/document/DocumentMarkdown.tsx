import { Children, isValidElement, type ReactNode } from "react";
import { type Components } from "react-markdown";

/** 見出しの文字から、目次のリンク先にする ID を作る（日本語はそのまま使う）。 */
export function slug(text: string): string {
  return `h-${text
    .trim()
    .replace(/[\s　]+/g, "-")
    .replace(/[^\p{L}\p{N}-]/gu, "")}`;
}

export function textOf(children: ReactNode): string {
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

export interface Heading {
  level: 2 | 3;
  text: string;
  id: string;
}

export function headingsOf(markdown: string, idOf: (text: string) => string): Heading[] {
  const result: Heading[] = [];
  let inCode = false;
  for (const line of markdown.split("\n")) {
    if (line.startsWith("```")) inCode = !inCode;
    if (inCode) continue;
    const match = /^(##|###)\s+(.+)$/.exec(line);
    if (match) {
      const text = match[2].replace(/\*\*/g, "").trim();
      result.push({ level: match[1].length as 2 | 3, text, id: idOf(text) });
    }
  }
  return result;
}

/** 文書の Markdown の見た目。見出しの印の作り方は、読むものごとに渡す */
export function documentComponents(idOf: (text: string) => string): Components {
  return {
    h1: ({ children }) => <h1 className="text-foreground mb-3 text-[24px] leading-snug font-semibold">{children}</h1>,
    h2: ({ children }) => (
      <h2
        id={idOf(textOf(children))}
        className="border-border text-foreground mt-10 mb-3 scroll-mt-6 border-b pb-2 text-[19px] font-semibold"
      >
        {children}
      </h2>
    ),
    h3: ({ children }) => (
      <h3 id={idOf(textOf(children))} className="text-primary mt-7 mb-2 scroll-mt-6 text-[16px] font-semibold">
        {children}
      </h3>
    ),
    p: ({ children }) => <p className="my-2 leading-relaxed">{children}</p>,
    ul: ({ children }) => <ul className="marker:text-muted-foreground my-2 list-disc space-y-1 pl-5">{children}</ul>,
    ol: ({ children }) => <ol className="marker:text-muted-foreground my-2 list-decimal space-y-1 pl-5">{children}</ol>,
    strong: ({ children }) => <strong className="text-foreground font-semibold">{children}</strong>,
    em: ({ children }) => <em className="text-muted-foreground not-italic">{children}</em>,
    a: ({ children, href }) => (
      <a href={href} target="_blank" rel="noreferrer" className="text-primary underline-offset-2 hover:underline">
        {children}
      </a>
    ),
    code: ({ children }) => <code className="bg-accent rounded px-1 py-0.5 font-mono text-[12px]">{children}</code>,
    table: ({ children }) => (
      <div className="ring-border my-3 overflow-x-auto rounded-lg ring-1">
        <table className="w-full border-collapse text-[13px]">{children}</table>
      </div>
    ),
    th: ({ children }) => <th className="bg-muted text-foreground px-3 py-2 text-left font-medium">{children}</th>,
    td: ({ children }) => <td className="border-border border-t px-3 py-1.5 align-top">{children}</td>,
  };
}
