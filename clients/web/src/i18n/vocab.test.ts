// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { i18n } from ".";
import {
  backupName,
  historyEventName,
  historyNoteText,
  loopMessageText,
  noteText,
  waitReasonText,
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

describe("修正項目の履歴（#466）", () => {
  const entry = (fields: Partial<Record<string, unknown>>) =>
    ({ event: "", note: "", event_code: null, event_values: {}, note_code: null, note_values: {}, ...fields }) as never;

  it("英語なら、出来事とメモの code から言い直す。中身のメモはそのまま", async () => {
    await i18n.changeLanguage("en");
    expect(
      historyEventName(entry({ event: "あなたが足した", event_code: "added", event_values: { source: "human" } })),
    ).toBe("Added by You");
    expect(historyEventName(entry({ event: "見送り", event_code: "declined" }))).toBe("Declined");
    expect(historyNoteText(entry({ note: "2 回目の試行", note_code: "attempt", note_values: { number: "2" } }))).toBe(
      "Attempt 2",
    );
    expect(historyNoteText(entry({ note: "図の向きを直した" }))).toBe("図の向きを直した");
    expect(historyEventName(entry({ event: "知らない出来事" }))).toBe("知らない出来事");
  });
});

describe("実行の待つわけ（#466）", () => {
  it("英語なら code の言い方、日本語なら記録の文", async () => {
    expect(
      waitReasonText("利用枠の上限（five_hour）。戻る時刻まで待つ", "quota_reset", { limit_type: "five_hour" }),
    ).toBe("利用枠の上限（five_hour）。戻る時刻まで待つ");
    await i18n.changeLanguage("en");
    expect(
      waitReasonText("利用枠の上限（five_hour）。戻る時刻まで待つ", "quota_reset", { limit_type: "five_hour" }),
    ).toBe("Usage limit reached (five_hour). Waiting until it resets");
    expect(waitReasonText("前の記録", null)).toBe("前の記録");
  });
});

describe("ループの知らせ（#466）", () => {
  it("英語なら code の言い方に、フェーズの英語の名前を差し込む", async () => {
    await i18n.changeLanguage("en");
    expect(
      loopMessageText({
        message: "計画が終わったので、実行を始めました",
        message_code: "phase_continues",
        message_values: { phase: "plan", following: "write" },
      }),
    ).toBe("Plan finished, so Write started");
    expect(loopMessageText({ message: "前の知らせ" })).toBe("前の知らせ");
  });
});

describe("ノードの結果のメモと章のメモ（#470）", () => {
  const picked = {
    note: "ch01 はじめに（2 回目の試行）（素材待ちで後回し：ch02、ch03）",
    note_code: "write_picked",
    note_values: {
      chapter: "ch01",
      title: "はじめに",
      attempt: 2,
      waiting: { code: "write_waiting", values: { chapters: ["ch02", "ch03"] } },
    },
  };

  it("英語なら code の言い方に値を差し込む。中に入ったメモ・並び・状態も英語にする", async () => {
    await i18n.changeLanguage("en");
    expect(noteText(picked)).toBe("ch01 はじめに (attempt 2) (waiting for assets, set aside: ch02, ch03)");
    expect(
      noteText({
        note: "x",
        note_code: "write_recorded_failed",
        note_values: { chapter: "ch01", chapter_status: "needs_human", reason: { code: "chapter_failed", values: {} } },
      }),
    ).toBe("ch01 → Needs review (Failed)");
    expect(
      noteText({
        note: "x",
        note_code: "review_verdict",
        note_values: { reviewer: "content", verdict: "passed", errors: 0 },
      }),
    ).toBe("Content review: passed (0 errors)");
    expect(noteText({ note: "x", note_code: "write_none_left", note_values: { waiting: "" } })).toBe(
      "No chapters left to write",
    );
  });

  it("日本語、code がない（役が書いた文・前の記録）、知らない code なら文のまま", async () => {
    expect(noteText(picked)).toBe(picked.note);
    await i18n.changeLanguage("en");
    expect(noteText({ note: "役の所見", note_code: "", note_values: {} })).toBe("役の所見");
    expect(noteText({ note: "前の記録" })).toBe("前の記録");
    expect(noteText({ note: "文", note_code: "nothing", note_values: {} })).toBe("文");
  });
});
