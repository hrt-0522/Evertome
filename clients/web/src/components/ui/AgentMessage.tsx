import Markdown, { type Components } from "react-markdown";

// 段落と箇条書きの中の 1 つの改行も、そのまま改行として見せる（Markdown では本来つながる）
const components: Components = {
  p: ({ children }) => <p className="whitespace-pre-wrap">{children}</p>,
  ul: ({ children }) => <ul className="marker:text-muted-foreground list-disc space-y-1 pl-5">{children}</ul>,
  ol: ({ children }) => <ol className="marker:text-muted-foreground list-decimal space-y-1 pl-5">{children}</ol>,
  li: ({ children }) => <li className="whitespace-pre-wrap">{children}</li>,
  strong: ({ children }) => <strong className="text-foreground font-semibold">{children}</strong>,
  a: ({ children, href }) => (
    <a href={href} target="_blank" rel="noreferrer" className="text-primary underline-offset-2 hover:underline">
      {children}
    </a>
  ),
  code: ({ children }) => (
    <code className="bg-accent rounded px-1 py-0.5 font-mono text-[0.9em] break-all">{children}</code>
  ),
  pre: ({ children }) => (
    <pre className="bg-inset overflow-x-auto rounded-lg p-2 font-mono text-[12.5px] [&_code]:bg-transparent [&_code]:p-0">
      {children}
    </pre>
  ),
  // 見出しは会話には大きすぎるので、太字の段落にする
  h1: ({ children }) => <p className="text-foreground font-semibold">{children}</p>,
  h2: ({ children }) => <p className="text-foreground font-semibold">{children}</p>,
  h3: ({ children }) => <p className="text-foreground font-semibold">{children}</p>,
};

/** エージェントの答え（段落・箇条書き・太字・コードだけの短い Markdown）を読みやすく見せる。 */
export function AgentMessage({ text }: { text: string }) {
  return (
    <div className="space-y-2.5">
      <Markdown components={components}>{text}</Markdown>
    </div>
  );
}
