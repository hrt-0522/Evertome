// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { LANGUAGE_KEY, i18n, initialLanguage, setLanguage } from ".";
import { en } from "./locales/en";
import { ja } from "./locales/ja";

function keysOf(value: unknown, prefix = ""): string[] {
  if (typeof value === "string") return [prefix];
  return Object.entries(value as Record<string, unknown>).flatMap(([key, child]) =>
    keysOf(child, prefix ? `${prefix}.${key}` : key),
  );
}

function valuesOf(value: unknown): string[] {
  if (typeof value === "string") return [value];
  return Object.values(value as Record<string, unknown>).flatMap(valuesOf);
}

const JAPANESE = /[぀-ヿ一-鿿]/;

describe("辞書（#429）", () => {
  it("英語と日本語の辞書は同じキーを持つ", () => {
    expect(keysOf(en).sort()).toEqual(keysOf(ja).sort());
  });

  it("英語の辞書に日本語が残っていない", () => {
    expect(valuesOf(en).filter((text) => JAPANESE.test(text))).toEqual([]);
  });

  it("差し込む値の名前は、どちらの言語でも同じ", () => {
    const names = (text: string) => [...text.matchAll(/\{\{(\w+)\}\}/g)].map((match) => match[1]).sort();
    const jaKeys = keysOf(ja);
    const pick = (dictionary: unknown, key: string) =>
      key.split(".").reduce<unknown>((node, part) => (node as Record<string, unknown>)[part], dictionary) as string;
    for (const key of jaKeys) {
      expect(names(pick(en, key)), key).toEqual(names(pick(ja, key)));
    }
  });
});

describe("初めの言語（#429）", () => {
  it("覚えた言語があれば、それを使う", () => {
    expect(initialLanguage("en", ["ja-JP"])).toBe("en");
    expect(initialLanguage("ja", ["en-US"])).toBe("ja");
  });

  it("覚えていなければ、ブラウザの言語（ja で始まれば日本語、ほかは英語）", () => {
    expect(initialLanguage(null, ["ja-JP", "en-US"])).toBe("ja");
    expect(initialLanguage(null, ["en-GB"])).toBe("en");
    expect(initialLanguage("fr", ["fr-FR"])).toBe("en");
  });
});

describe("言語を選ぶ（#429）", () => {
  it("選んだ言語を覚え、<html lang> と訳を切り替える", async () => {
    await setLanguage("en");
    expect(window.localStorage.getItem(LANGUAGE_KEY)).toBe("en");
    expect(document.documentElement.lang).toBe("en");
    expect(i18n.t("common.close")).toBe("Close");
    await setLanguage("ja");
    expect(i18n.t("common.close")).toBe("閉じる");
    expect(document.documentElement.lang).toBe("ja");
  });
});

/**
 * 訳し終えたファイル。ここに足したファイルは、画面に出す日本語をすべて辞書に出してある
 * （コメントは除く）。ページを訳すたびに足す（#394）。
 */
const TRANSLATED_FILES = [
  "components/layout/AppShell.tsx",
  "components/trace/SpanDetail.tsx",
  "components/trace/Waterfall.tsx",
  "components/ui/CloseText.tsx",
  "components/ui/DataTable.tsx",
  "components/ui/StatusBadge.tsx",
  "components/ui/dialog.tsx",
  "components/ui/sheet.tsx",
  "lib/statusBoard.ts",
  "lib/traceVerdicts.ts",
  "pages/BooksPage.tsx",
  "pages/StatusPage.tsx",
  "pages/TraceDetailPage.tsx",
  "pages/TracesPage.tsx",
  "components/layout/ChatPanel.tsx",
  "components/layout/LoginPanel.tsx",
  "components/layout/LogoutButton.tsx",
  "components/layout/RunHeader.tsx",
  "components/layout/RunTabs.tsx",
  "components/layout/ServerNotice.tsx",
  "components/layout/SessionGate.tsx",
  "components/ui/ResizeHandle.tsx",
  "pages/SettingsPage.tsx",
  "routes.tsx",
  "components/book/AssetTasks.tsx",
  "components/book/ControlBar.tsx",
  "components/book/LoopDiagram.tsx",
  "components/book/NewBookDialog.tsx",
  "components/book/YourTurnPanel.tsx",
  "components/intake/ChangePanel.tsx",
  "components/intake/DraftPanel.tsx",
  "components/intake/QuestionForm.tsx",
  "components/intake/RequirementsDocument.tsx",
  "components/intake/ResourcePanel.tsx",
  "lib/bookId.ts",
  "lib/bookOverview.ts",
  "pages/BookPage.tsx",
  "pages/DocumentsPage.tsx",
  "pages/IntakePage.tsx",
  "components/graph/GraphNode.tsx",
  "components/graph/GraphView.tsx",
  "components/metrics/BucketTable.tsx",
  "components/metrics/DurationBars.tsx",
  "components/metrics/TokenBars.tsx",
  "lib/spans.ts",
  "pages/ChapterPage.tsx",
  "pages/ChaptersPage.tsx",
  "pages/DomainPage.tsx",
  "pages/MetricsPage.tsx",
  "pages/OverviewPage.tsx",
  "pages/RolesPage.tsx",
  "pages/RunsPage.tsx",
  "pages/TracePage.tsx",
<<<<<<< HEAD
  "components/LedgerCandidates.tsx",
  "pages/FinishPage.tsx",
  "pages/LedgerPage.tsx",
  "pages/LinksPage.tsx",
  "pages/RevisePage.tsx",
=======
>>>>>>> origin/main
];

/** コメント（// と /* … *\/ と {/* … *\/}）を除いた中身 */
function withoutComments(source: string): string {
  return source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");
}

// 画面のソース（文字のまま読む）
const SOURCES = import.meta.glob<string>(["../**/*.tsx", "../**/*.ts"], {
  query: "?raw",
  import: "default",
  eager: true,
});

describe("訳し終えたファイル（#394）", () => {
  it.each(TRANSLATED_FILES)("%s に、画面に出す日本語の直書きがない", (file) => {
    const raw = SOURCES[`../${file}`];
    expect(raw, file).toBeDefined();
    // サーバーが返す値との比べ合わせなど、画面に出さない日本語は行末の「// i18n-ignore」で除く（#440 で ID にするまで）
    const kept = raw
      .split("\n")
      .filter((line) => !line.includes("// i18n-ignore"))
      .join("\n");
    const source = withoutComments(kept);
    const lines = source.split("\n").filter((line) => JAPANESE.test(line));
    expect(lines).toEqual([]);
  });
});
