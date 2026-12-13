/**
 * 同梱の使い方（src/evertome/manual/ の Markdown）を画面で読むための場所の計算（#487、ADR 0089）。
 * サーバーは使い方のファイルを /manual/<場所> でそのまま出す。画面は /guide/<ページ> で、
 * <ページ> は使い方の中の場所から .md を除いたもの（例：getting-started/tutorial）。
 */

/** サーバーが使い方のファイルを出す場所 */
export const MANUAL_FILES = "/manual";

/** 目次のページ */
export const GUIDE_INDEX = "index";

/** 「a/b/../c」のような場所を、使い方の根から数えた形にする。外に出るなら null */
function normalize(parts: string[]): string | null {
  const result: string[] = [];
  for (const part of parts) {
    if (part === "" || part === ".") continue;
    if (part === "..") {
      if (!result.length) return null;
      result.pop();
    } else {
      result.push(part);
    }
  }
  return result.join("/");
}

/** ページのあるフォルダ（根なら空） */
function folderOf(page: string): string[] {
  const parts = page.split("/");
  parts.pop();
  return parts;
}

/** URL の残り（/guide/ のあと）から、読むページを決める。外を指すものや空は目次 */
export function guidePageOf(rest: string | undefined): string {
  if (!rest) return GUIDE_INDEX;
  const page = normalize(rest.split("/"));
  return page ? page.replace(/\.md$/, "") : GUIDE_INDEX;
}

export type GuideLinkTarget =
  { kind: "guide"; page: string; hash: string } | { kind: "anchor"; hash: string } | { kind: "external"; href: string };

/** 使い方の中のリンクを、画面の中のページ・同じページの見出し・外のサイトに分ける */
export function guideLinkTarget(page: string, href: string): GuideLinkTarget {
  if (/^[a-z][a-z0-9+.-]*:/i.test(href)) return { kind: "external", href };
  const [path, hash = ""] = href.split("#", 2);
  if (!path) return { kind: "anchor", hash: decodeURIComponent(hash) };
  const resolved = normalize([...folderOf(page), ...path.split("/")]);
  if (resolved === null || !resolved.endsWith(".md")) return { kind: "external", href };
  return { kind: "guide", page: resolved.replace(/\.md$/, ""), hash: decodeURIComponent(hash) };
}

/** 写真の場所（ページからの相対）を、サーバーが出す場所にする */
export function guideImageSource(page: string, source: string): string {
  if (/^[a-z][a-z0-9+.-]*:/i.test(source) || source.startsWith("/")) return source;
  const resolved = normalize([...folderOf(page), ...source.split("/")]);
  return resolved === null ? "" : `${MANUAL_FILES}/${resolved}`;
}

/** 見出しの印（GitHub と同じ作り方。ほかのページから #見出し で飛べるように合わせる） */
export function guideAnchor(text: string): string {
  return text
    .trim()
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s_-]/gu, "")
    .replace(/\s/g, "-");
}

export type AlertLabels = Record<"note" | "tip" | "important" | "warning" | "caution", string>;

/** GitHub の注意書き（> [!NOTE] など）の印を、太字の見出しにする */
export function markAlerts(markdown: string, labels: AlertLabels): string {
  return markdown.replace(
    /^> \[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]$/gm,
    (_, kind: string) => `> **${labels[kind.toLowerCase() as keyof AlertLabels]}**\n>`,
  );
}
