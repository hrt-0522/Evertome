// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { i18n } from ".";
import {
  backupName,
  chapterStatusName,
  edgeName,
  graphName,
  nodeName,
  problemMessage,
  publishTargetName,
  resourceKindName,
  revisionPageName,
  revisionSourceName,
  revisionStatusName,
  traceName,
  waitName,
  yourTurnTitle,
} from "./vocab";

afterEach(async () => {
  await i18n.changeLanguage("ja");
});

describe("サーバーが ID で返す言葉を、画面の言語で言う（#440）", () => {
  it("英語なら、グラフ・ノード・矢印の名前を辞書から引く", async () => {
    await i18n.changeLanguage("en");
    expect(graphName("finish", "仕上げ")).toBe("Polish");
    expect(nodeName("chapter", "writer", "執筆")).toBe("Write");
    expect(edgeName("chapter", "gate", "failed", "次の周")).toBe("Next round");
  });

  it("日本語なら、サーバーの名前をそのまま使う", () => {
    expect(graphName("finish", "仕上げ")).toBe("仕上げ");
    expect(nodeName("chapter", "writer", "執筆")).toBe("執筆");
  });

  it("辞書にないグラフ・ノードは、サーバーの名前か ID にする", async () => {
    await i18n.changeLanguage("en");
    expect(graphName("book", null)).toBe("book");
    expect(nodeName("book", "pick_chapter", null)).toBe("pick_chapter");
  });

  it("状態・出どころ・種類・待ち・控え・公開の先・あなたの番を英語で言う", async () => {
    await i18n.changeLanguage("en");
    expect(chapterStatusName("needs_human", [])).toBe("Needs review");
    expect(chapterStatusName("todo", ["fig-1"])).toBe("Waiting for assets");
    expect(revisionStatusName("declined")).toBe("Declined");
    expect(revisionSourceName("human")).toBe("You");
    expect(resourceKindName("image")).toBe("Image");
    expect(waitName("quota")).toBe("Waiting for usage limit");
    expect(backupName("none")).toBe("Not set up");
    expect(publishTargetName("preview")).toBe("Preview");
    expect(yourTurnTitle("revisions")).toBe("Triage revisions");
  });

  it("日本語の言葉はサーバーと同じ", () => {
    expect(chapterStatusName("passed", [])).toBe("合格");
    expect(revisionSourceName("human")).toBe("あなた");
    expect(waitName("person")).toBe("あなたの番");
  });

  it("修正のページの名前は、種類・番号・題から作る", async () => {
    await i18n.changeLanguage("en");
    expect(revisionPageName({ kind: "cover", number: null, title: null, label: "表紙" })).toBe("Cover");
    expect(revisionPageName({ kind: "chapter", number: "2", title: "Agents", label: "" })).toBe("Chapter 2  Agents");
    expect(revisionPageName({ kind: "appendix", number: "A", title: "Glossary", label: "" })).toBe(
      "Appendix A  Glossary",
    );
  });

  it("トレースの名前は、仕事の単位と章・修正項目と試行の番号から作る", async () => {
    await i18n.changeLanguage("en");
    expect(traceName({ unit: "chapter", chapter_id: "ch01", revision_id: null, attempt: 2, label: "" })).toBe(
      "ch01 attempt 2",
    );
    expect(traceName({ unit: "revision", chapter_id: "ch01", revision_id: "r3", attempt: null, label: "" })).toBe(
      "r3 attempt",
    );
    expect(traceName({ unit: "plan", chapter_id: null, revision_id: null, attempt: null, label: "" })).toBe(
      "Plan attempt",
    );
  });

  it("失敗は、英語なら code の決まった文、日本語ならサーバーの detail", async () => {
    expect(problemMessage("run_missing", "実行がありません：r1")).toBe("実行がありません：r1");
    await i18n.changeLanguage("en");
    expect(problemMessage("run_missing", "実行がありません：r1")).toBe("The run was not found.");
    expect(problemMessage("brand_new_code", "新しい失敗")).toBe("The request failed (brand_new_code).");
    expect(problemMessage(null, "500 Internal Server Error")).toBe("500 Internal Server Error");
  });
});
