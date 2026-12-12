import { graphName, nodeName, yourTurnTitle } from "../i18n/vocab";
import { i18n } from "../i18n";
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

function writeLoop(): LoopStep[] {
  return [
    { id: "write", label: i18n.t("overview.step.write.label"), about: i18n.t("overview.step.write.about") },
    { id: "review", label: i18n.t("overview.step.review.label"), about: i18n.t("overview.step.review.about") },
    { id: "gate", label: i18n.t("overview.step.gate.label"), about: i18n.t("overview.step.gate.about") },
  ];
}

function reviseLoop(): LoopStep[] {
  return [
    { id: "judge", label: i18n.t("overview.step.judge.label"), about: i18n.t("overview.step.judge.about") },
    { id: "fix", label: i18n.t("overview.step.fix.label"), about: i18n.t("overview.step.fix.about") },
    { id: "review", label: i18n.t("overview.step.review.label"), about: i18n.t("overview.step.reviseReview.about") },
    { id: "gate", label: i18n.t("overview.step.gate.label"), about: i18n.t("overview.step.reviseGate.about") },
  ];
}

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

/** 役の名前（図の輪の段と同じ言葉。輪にない役は役の ID のまま） */
export function roleLabel(role: string): string {
  const step = ROLE_STEPS[role];
  return [...writeLoop(), ...reviseLoop()].find((item) => item.id === step)?.label ?? role;
}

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
  const graph = graphName(latest.graph, latest.graph_label);
  const parts = [i18n.t("overview.latest", { graph, status: statusLabel(latest.status) })];
  if (latest.outcome_label)
    parts.push(
      i18n.t("overview.latestOutcome", { outcome: nodeName(latest.graph, latest.outcome, latest.outcome_label) }),
    );
  if (latest.wait_until) parts.push(i18n.t("overview.latestWait", { time: formatDateTime(latest.wait_until) }));
  return parts.join("");
}

function writingText(writing: NonNullable<BookSummary["writing"]>): string {
  const { counts, chapters } = writing;
  const parts = [i18n.t("overview.writing", { chapters: chapters.length, passed: counts.passed, todo: counts.todo })];
  if (writing.waiting) parts.push(i18n.t("overview.writingWaiting", { count: writing.waiting }));
  if (counts.needs_human) parts.push(i18n.t("overview.writingNeedsHuman", { count: counts.needs_human }));
  return parts.join("") + i18n.t("overview.period");
}

function revisionText(revisions: NonNullable<BookSummary["revisions"]>): string {
  const { counts } = revisions;
  const parts = [i18n.t("overview.revisionsYours", { count: revisions.yours ?? 0 })];
  if (revisions.unjudged) parts.push(i18n.t("overview.revisionsUnjudged", { count: revisions.unjudged }));
  parts.push(i18n.t("overview.revisionsRest", { waiting: counts.accepted + counts.fixing, fixed: counts.fixed }));
  return parts.join("") + i18n.t("overview.period");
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
      title: i18n.t("overview.phase.requirements"),
      state: committed ? "done" : "yours",
      link: intakeLink(book.id),
      action: committed ? i18n.t("overview.requirements.view") : i18n.t("overview.requirements.start"),
      summary: committed
        ? i18n.t("overview.requirements.version", {
            number: latestVersion?.number,
            time: formatDateTime(latestVersion?.committed_at),
          })
        : i18n.t("overview.requirements.about"),
    },
    {
      id: "plan",
      title: i18n.t("overview.phase.plan"),
      state: stateOf("plan", planDone),
      link: planDone
        ? documentsLink(book.id)
        : planRun
          ? runLink(book.id, planRun.run_id)
          : committed
            ? runsLink(book.id)
            : undefined,
      action: planDone
        ? i18n.t("overview.plan.viewDocs")
        : planRun
          ? i18n.t("overview.plan.watch")
          : committed
            ? i18n.t("overview.plan.runs")
            : i18n.t("overview.plan.afterRequirements"),
      summary:
        planRun && !planDone
          ? latestText(planRun)
          : planDone
            ? i18n.t("overview.plan.fixed", {
                version: status?.design_version ? ` ${status.design_version} ` : "",
              }) + (writing ? "" : i18n.t("overview.plan.continues"))
            : !committed
              ? i18n.t("overview.plan.waitRequirements")
              : i18n.t("overview.plan.notStarted"),
    },
    {
      id: "write",
      title: i18n.t("overview.phase.write"),
      // 取り込んだ本のように実行の記録がなくても、全章を書き終えていれば済み
      state: stateOf("write", writeDone),
      link: writeRun ? runLink(book.id, writeRun.run_id) : planDone ? runsLink(book.id) : undefined,
      action: writeRun
        ? i18n.t("overview.write.watch")
        : writtenAll
          ? i18n.t("overview.write.runs")
          : planDone
            ? i18n.t("overview.write.continuesAfterPlan")
            : i18n.t("overview.write.afterPlan"),
      summary:
        (writing ? writingText(writing) : i18n.t("overview.write.about")) +
        (writeRun ? ` ${latestText(writeRun)}` : ""),
      loop: writeLoop(),
      loopBack: i18n.t("overview.write.loopBack"),
    },
    {
      id: "finish",
      title: i18n.t("overview.phase.finish"),
      state: stateOf("finish", finished),
      link: writtenAll ? finishLink(book.id) : undefined,
      action: finished
        ? i18n.t("overview.finish.report")
        : writtenAll
          ? i18n.t("overview.finish.continuesAfterWrite")
          : i18n.t("overview.finish.afterWrite"),
      summary: finished ? i18n.t("overview.finish.done") : i18n.t("overview.finish.about"),
    },
    {
      id: "revise",
      title: i18n.t("overview.phase.revise"),
      // 修正に終わりはない（済みにしない）
      state: running === "revise" ? "now" : finished ? "next" : "later",
      link: writing ? revisionsLink(book.id) : undefined,
      action: writing ? i18n.t("overview.revise.view") : i18n.t("overview.revise.afterWrite"),
      summary: revisions ? revisionText(revisions) : i18n.t("overview.revise.about"),
      loop: reviseLoop(),
      loopBack: i18n.t("overview.revise.loopBack"),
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

/** あなたの番 1 つの行き先（素材は本の概要の下の欄） */
export function yourTurnTarget(bookId: string, id: YourTurnItem["id"]): Pick<YourTurnItem, "link" | "anchor"> {
  if (id === "login") return { link: settingsLink() };
  if (id === "revisions") return { link: revisionsLink(bookId) };
  if (id === "assets") return { anchor: "assets" };
  return { link: intakeLink(bookId) };
}

/**
 * あなたの番（人の答えを待っているもの。ui.md 5 節）。決め方はサーバー（application/status.py。#379）で、
 * ここでは行き先を付けるだけ。エージェントのログインは本ごとでないので、画面が先頭に足す。
 */
export function yourTurnItems(summary: BookSummary, loginState: LoginStatus["state"] | null): YourTurnItem[] {
  const bookId = summary.book.id;
  const items: YourTurnItem[] = [];
  if (loginState && loginState !== "ok") {
    items.push({
      id: "login",
      title: i18n.t("overview.login"),
      count: null,
      ...yourTurnTarget(bookId, "login"),
    });
  }
  for (const item of summary.your_turn ?? []) {
    items.push({
      id: item.id,
      title: yourTurnTitle(item.id, item.title),
      count: item.count,
      ...yourTurnTarget(bookId, item.id),
    });
  }
  return items;
}
