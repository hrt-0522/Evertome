import { describe, expect, it } from "vitest";
import { guideAnchor, guideImageSource, guideLinkTarget, guidePageOf, markAlerts } from "./guide";

describe("使い方のページの場所", () => {
  it("URL の残りから、使い方のページ（.md を除いた場所）を出す", () => {
    expect(guidePageOf(undefined)).toBe("index");
    expect(guidePageOf("")).toBe("index");
    expect(guidePageOf("guides/books")).toBe("guides/books");
    expect(guidePageOf("guides/books/")).toBe("guides/books");
  });

  it("使い方の外（.. や絶対の場所）は目次にする", () => {
    expect(guidePageOf("../pyproject")).toBe("index");
    expect(guidePageOf("guides/../../x")).toBe("index");
  });
});

describe("使い方の中のリンク", () => {
  it("同じ使い方の .md へのリンクは、画面の中の使い方のページにする", () => {
    expect(guideLinkTarget("getting-started/tutorial", "setup.md")).toEqual({
      kind: "guide",
      page: "getting-started/setup",
      hash: "",
    });
    expect(guideLinkTarget("getting-started/tutorial", "../guides/books.md")).toEqual({
      kind: "guide",
      page: "guides/books",
      hash: "",
    });
    expect(guideLinkTarget("getting-started/tutorial", "setup.md#試すだけのとき")).toEqual({
      kind: "guide",
      page: "getting-started/setup",
      hash: "試すだけのとき",
    });
    expect(guideLinkTarget("index", "faq.md")).toEqual({ kind: "guide", page: "faq", hash: "" });
  });

  it("同じページの見出しへのリンクと、外のサイトへのリンクを分ける", () => {
    expect(guideLinkTarget("faq", "#ログイン")).toEqual({ kind: "anchor", hash: "ログイン" });
    expect(guideLinkTarget("faq", "https://github.com/hrt-0522/evertome")).toEqual({
      kind: "external",
      href: "https://github.com/hrt-0522/evertome",
    });
    expect(guideLinkTarget("faq", "http://127.0.0.1:8765")).toEqual({
      kind: "external",
      href: "http://127.0.0.1:8765",
    });
  });
});

describe("使い方の写真", () => {
  it("ページからの相対の場所を、サーバーが出す使い方のファイルの場所にする", () => {
    expect(guideImageSource("getting-started/tutorial", "../images/overview.png")).toBe("/manual/images/overview.png");
    expect(guideImageSource("index", "images/overview.png")).toBe("/manual/images/overview.png");
  });
});

describe("見出しの印", () => {
  it("GitHub と同じ形で見出しから印を作る（ページをまたぐリンクの # と合わせる）", () => {
    expect(guideAnchor("試すだけのとき")).toBe("試すだけのとき");
    expect(guideAnchor("手順 1：本を作る")).toBe("手順-1本を作る");
    expect(guideAnchor("Start と Stop")).toBe("start-と-stop");
    expect(guideAnchor("要件書を確定する（「作る」）")).toBe("要件書を確定する作る");
  });
});

describe("注意書きの箱", () => {
  it("> [!NOTE] などの印を、見出しの言葉に置き換える", () => {
    const labels = { note: "メモ", tip: "ヒント", important: "大事", warning: "注意", caution: "気をつける" };
    expect(markAlerts("> [!NOTE]\n> 本物の本では", labels)).toBe("> **メモ**\n>\n> 本物の本では");
    expect(markAlerts("> [!WARNING]\n> 消えます", labels)).toBe("> **注意**\n>\n> 消えます");
    expect(markAlerts("ふつうの文 [!NOTE]", labels)).toBe("ふつうの文 [!NOTE]");
  });
});
