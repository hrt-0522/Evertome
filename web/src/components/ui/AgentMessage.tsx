import Markdown, { type Components } from "react-markdown";

// 段落と箇条書きの中の 1 つの改行も、そのまま改行として見せる（Markdown では本来つながる）
const components: Components = {
  p: ({ children }) => <p className="whitespace-pre-wrap">{children}</p>,
  ul: ({ children }) => <ul className="list-disc space-y-1 pl-5 marker:text-slate-500">{children}</ul>,
  ol: ({ children }) => <ol className="list-decimal space-y-1 pl-5 marker:text-slate-500">{children}</ol>,
  li: ({ children }) => <li className="whitespace-pre-wrap">{children}</li>,
  strong: ({ children }) => <strong className="font-semibold text-slate-50">{children}</strong>,
  a: ({ children, href }) => (
    <a href={href} target="_blank" rel="noreferrer" className="text-cyan-300 underline-offset-2 hover:underline">
      {children}
    </a>
  ),
  code: ({ children }) => (
    <code className="rounded bg-white/10 px-1 py-0.5 font-mono text-[0.9em] break-all">{children}</code>
  ),
  pre: ({ children }) => (
    <pre className="overflow-x-auto rounded-lg bg-black/30 p-2 font-mono text-[12.5px] [&_code]:bg-transparent [&_code]:p-0">
      {children}
    </pre>
  ),
  // 見出しは会話には大きすぎるので、太字の段落にする
  h1: ({ children }) => <p className="font-semibold text-slate-50">{children}</p>,
  h2: ({ children }) => <p className="font-semibold text-slate-50">{children}</p>,
  h3: ({ children }) => <p className="font-semibold text-slate-50">{children}</p>,
};

/** エージェントの答え（段落・箇条書き・太字・コードだけの短い Markdown）を読みやすく見せる。 */
export function AgentMessage({ text }: { text: string }) {
  return (
    <div className="space-y-2.5">
      <Markdown components={components}>{text}</Markdown>
    </div>
  );
}
