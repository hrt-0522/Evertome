import type { BookSummary, IntakeState, LoginStatus, RunDetail } from "../api/models";
import { statusLabel } from "../components/ui/StatusBadge";
import { formatDateTime } from "./format";
import {
  type PageLink,
  documentsLink,
  finishLink,
  intakeLink,
  revisionsLink,
  runLink,
  runsLink,
  settingsLink,
} from "./router";

/**
 * 本の概要（ハブ。#358、docs/design/ui.md 3・5・6 節）に出すものを、本の状態から決める。
 * 画面の部品は描くだけにし、決め方はここに集めてテストする。
 */

export type PhaseId = "requirements" | "plan" | "write" | "finish" | "revise";
/** done：済み、now：ループが動いている、yours：あなたの番、next：次に始まる、later：まだ */
export type PhaseState = "done" | "now" | "yours" | "next" | "later";
export type StepId = "write" | "review" | "gate" | "judge" | "fix";

export interface LoopStep {
  id: StepId;
  label: string;
  /** 何をする役か（図の下の文と、読み上げに使う） */
  about: string;
}

export interface OverviewPhase {
  id: PhaseId;
  title: string;
  state: PhaseState;
  /** 要約の文 */
  summary: string;
  /** 詳しいページ。ないのはまだ使えないフェーズ */
  link?: PageLink;
  action: string;
  /** フェーズの中の輪（実行と修正だけ） */
  loop?: LoopStep[];
  /** 輪の戻り道の説明 */
  loopBack?: string;
}

const WRITE_LOOP: LoopStep[] = [
  { id: "write", label: "書く役", about: "章を書く（執筆）" },
  { id: "review", label: "確かめる役", about: "内容・出典を検査する（入れた本はコードも動かす）" },
  { id: "gate", label: "関門", about: "機械の検査と検査役の判定で合否を決める" },
];

const REVISE_LOOP: LoopStep[] = [
  { id: "judge", label: "振り分け役", about: "修正項目を採用・却下・あなたの判断待ちに分ける" },
  { id: "fix", label: "直す役", about: "採用した項目を 1 件ずつ直す" },
  { id: "review", label: "確かめる役", about: "直したところの内容・出典を検査する" },
  { id: "gate", label: "関門", about: "検査の判定で合否を決める" },
];

/** 動いている役（ノードの role）を、図の輪の段に読み替える */
const ROLE_STEPS: Record<string, StepId> = {
  writer: "write",
  content_reviewer: "review",
  citation_reviewer: "review",
  code_verifier: "review",
  revision_judge: "judge",
  fixer: "fix",
  revision_content_reviewer: "review",
  revision_citation_reviewer: "review",
};

/** 輪のあるグラフ（章の試行・修正の項目・修正の振り分け） */
const LOOP_GRAPHS = new Set(["chapter", "write", "revision", "revise"]);

export function currentStep(detail: RunDetail | null): StepId | null {
  const current = detail?.checkpoint?.current;
  if (!current || !LOOP_GRAPHS.has(current.graph)) return null;
  if (current.node === "gate") return "gate";
  const node = detail?.graph?.graphs[current.graph]?.nodes.find((item) => item.id === current.node);
  return (node?.role && ROLE_STEPS[node.role]) || null;
}

type LatestRun = NonNullable<NonNullable<BookSummary["status"]>["latest_run"]>;

function latestText(latest: LatestRun): string {
  const graph = latest.graph_label || latest.graph;
  const parts = [`${graph}：${statusLabel(latest.status)}`];
  if (latest.outcome_label) parts.push(`（${latest.outcome_label}）`);
  if (latest.wait_until) parts.push(`（${formatDateTime(latest.wait_until)} まで待ち）`);
  return parts.join("");
}

function writingText(writing: NonNullable<BookSummary["writing"]>): string {
  const { counts, chapters } = writing;
  const parts = [`${chapters.length} 章のうち、合格 ${counts.passed}・これから ${counts.todo}`];
  if (writing.waiting) parts.push(`（うち素材待ち ${writing.waiting}）`);
  if (counts.needs_human) parts.push(`・要確認 ${counts.needs_human}`);
  return parts.join("") + "。";
}

function revisionText(revisions: NonNullable<BookSummary["revisions"]>): string {
  const { counts } = revisions;
  const parts = [`あなたの判断待ち ${revisions.yours ?? 0}`];
  if (revisions.unjudged) parts.push(`・振り分け待ち ${revisions.unjudged}`);
  parts.push(`・直す待ち ${counts.accepted + counts.fixing}・直した ${counts.fixed}`);
  return parts.join("") + "。";
}

/** 要件定義 → 計画 → 実行 → 仕上げ → 修正 の 5 つのフェーズの今の様子 */
export function overviewPhases(summary: BookSummary, intake: IntakeState | null): OverviewPhase[] {
  const { book, status, writing, revisions } = summary;
  const versions = intake?.versions ?? [];
  const committed = versions.length > 0;
  const latest = status?.latest_run;
  const running = status?.alive ? status.graph : null;
  // 見ているグラフ（最後に Start したもの）の実行だけが latest に入る
  const planRun = status?.graph === "plan" ? latest : null;
  const writeRun = status?.graph === "write" ? latest : null;
  const planned = committed && status?.next_graph !== "plan" && !!status?.design_version;
  const writtenAll = !!writing && writing.chapters.length > 0 && writing.counts.todo === 0;
  // 仕上げのグラフが終わったら修正のフェーズ（awaiting_human は前の作りの名残。仕上げ済みとして扱う）
  const finishStatus = summary.finish?.status;
  const finished = finishStatus === "completed" || finishStatus === "awaiting_human";
  // 先のフェーズが済んでいれば、前のフェーズも済み（取り込んだ本は、章の記録がそろっていないことがある）
  const writeDone = finished || (writtenAll && (!writeRun || writeRun.status === "completed"));
  const planDone = planned || writeDone;
  const stateOf = (id: PhaseId, done: boolean): PhaseState => {
    if (running === id) return "now";
    if (done) return "done";
    // 次に Start で始まるもの（何かが動いているあいだは、今ここだけを光らせる）
    return !running && status?.next_graph === id && committed ? "next" : "later";
  };
  const latestVersion = versions.at(-1);

  return [
    {
      id: "requirements",
      title: "要件定義",
      state: committed ? "done" : "yours",
      link: intakeLink(book.id),
      action: committed ? "要件書を見る・変える" : "要件定義を始める",
      summary: committed
        ? `要件書のバージョン ${latestVersion?.number}（${formatDateTime(latestVersion?.committed_at)}）`
        : "エージェントと対話して要件書を作ります。「作る」で計画が始まります。",
    },
    {
      id: "plan",
      title: "計画",
      state: stateOf("plan", planDone),
      link: planDone
        ? documentsLink(book.id)
        : planRun
          ? runLink(book.id, planRun.run_id)
          : committed
            ? runsLink(book.id)
            : undefined,
      action: planDone
        ? "設計書を見る"
        : planRun
          ? "動いている様子を見る"
          : committed
            ? "実行の一覧"
            : "要件定義のあとに始めます",
      summary:
        planRun && !planDone
          ? latestText(planRun)
          : planDone
            ? `設計書${status?.design_version ? ` ${status.design_version} ` : ""}が確定しています。` +
              (writing ? "" : "続けて実行が始まります。")
            : !committed
              ? "要件書を作ると始まります。"
              : "まだ始まっていません。Start で始めます。",
    },
    {
      id: "write",
      title: "実行",
      // 取り込んだ本のように実行の記録がなくても、全章を書き終えていれば済み
      state: stateOf("write", writeDone),
      link: writeRun ? runLink(book.id, writeRun.run_id) : planDone ? runsLink(book.id) : undefined,
      action: writeRun
        ? "動いている様子を見る"
        : writtenAll
          ? "実行の一覧を見る"
          : planDone
            ? "計画のあとに続けて始まります"
            : "計画のあとに始めます",
      summary:
        (writing ? writingText(writing) : "章ごとに執筆し、内容の検査と出典の検査に合格するまで直します。") +
        (writeRun ? ` ${latestText(writeRun)}` : ""),
      loop: WRITE_LOOP,
      loopBack: "関門で不合格なら、指摘を渡して書く役に戻ります（1 回の試行で 2 周まで、試行は 2 回まで）。",
    },
    {
      id: "finish",
      title: "仕上げ",
      state: stateOf("finish", finished),
      link: writtenAll ? finishLink(book.id) : undefined,
      action: finished ? "報告を見る" : writtenAll ? "実行のあとに続けて始まります" : "実行のあとに始めます",
      summary: finished
        ? "仕上げました。ここからは修正のフェーズです。"
        : "本を部ごとに通して読み、表記・用語・言い回し・図をそろえます。章をまたぐ食い違いは直さず、修正項目にします。",
    },
    {
      id: "revise",
      title: "修正",
      // 修正に終わりはない（済みにしない）
      state: running === "revise" ? "now" : finished ? "next" : "later",
      link: writing ? revisionsLink(book.id) : undefined,
      action: writing ? "修正項目を見る・足す" : "実行のあとに使えます",
      summary: revisions
        ? revisionText(revisions)
        : "あなたの指摘・読者のフィードバック・機械の検査を修正項目にして、直し続けます。",
      loop: REVISE_LOOP,
      loopBack: "関門で不合格なら、指摘を渡して直す役に戻ります。",
    },
  ];
}

export interface YourTurnItem {
  id: "login" | "requirements" | "questions" | "change" | "revisions" | "assets";
  title: string;
  /** 待っている数（数えられないものは null） */
  count: number | null;
  link?: PageLink;
  /** 同じページの中の欄（素材は概要の下にある） */
  anchor?: string;
}

/**
 * あなたの番（人の答えを待っているもの。ui.md 5 節）。ループを止めているものから順に並べる。
 * 仕上げにはあなたが決めることがなく、要確認の章は修正のフェーズで自動で修正項目になるので、ここには出さない。
 */
export function yourTurnItems(
  summary: BookSummary,
  intake: IntakeState | null,
  loginState: LoginStatus["state"] | null,
): YourTurnItem[] {
  const { book, revisions, assets } = summary;
  const items: YourTurnItem[] = [];
  if (loginState && loginState !== "ok") {
    items.push({ id: "login", title: "エージェントのログインを入れる", count: null, link: settingsLink() });
  }
  const committed = (intake?.versions.length ?? 0) > 0;
  const questions = intake?.pending_questions.length ?? 0;
  if (questions > 0) {
    items.push({ id: "questions", title: "要件定義の質問に答える", count: questions, link: intakeLink(book.id) });
  } else if (intake && !committed) {
    items.push({ id: "requirements", title: "要件定義を進めて要件書を作る", count: null, link: intakeLink(book.id) });
  }
  const change = intake?.change;
  const working = change?.status === "assessing" || change?.status === "applying";
  if (
    change &&
    !working &&
    change.decision !== "whole" &&
    (change.decision === "" || change.status === "apply_failed")
  ) {
    items.push({ id: "change", title: "要件の変更の進め方を選ぶ", count: null, link: intakeLink(book.id) });
  }
  if (revisions?.yours) {
    items.push({ id: "revisions", title: "修正項目を判断する", count: revisions.yours, link: revisionsLink(book.id) });
  }
  const unplaced = (assets ?? []).filter((asset) => !asset.placed).length;
  if (unplaced > 0) {
    items.push({ id: "assets", title: "素材を置く", count: unplaced, anchor: "assets" });
  }
  return items;
}
