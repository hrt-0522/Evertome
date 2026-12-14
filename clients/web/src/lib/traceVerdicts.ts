import type { ChapterRound, RoundReview, Span } from "../api/models";
import { i18n } from "../i18n";
import { ATTR } from "./spans";

const ROUND = "graphloop.context.round";

/** 検査役の名前と、周の記録の中の判定（write/rounds/ のファイル） */
const REVIEWERS: Record<
  string,
  { label: "content" | "citations" | "verify"; pick: (round: ChapterRound) => RoundReview | null }
> = {
  content_reviewer: { label: "content", pick: (round) => round.content },
  citation_reviewer: { label: "citations", pick: (round) => round.citations },
  code_verifier: { label: "verify", pick: (round) => round.verify },
};

export interface Verdict {
  text: string;
  passed: boolean;
}

function findings(count: number) {
  return count > 0 ? i18n.t("verdict.findings", { count }) : "";
}

/**
 * スパンの横に出す判定（#349）。関門のノードはその周の合否と指摘の数、検査役のエージェントは
 * その役の判定。周の記録がなければ、関門は札（outcome）だけで出し、検査役には出さない。
 */
export function verdictFor(span: Span, rounds: ChapterRound[]): Verdict | null {
  const roundNumber = span.attributes[ROUND];
  const round = rounds.find((entry) => entry.round === roundNumber) ?? null;
  if (span.attributes[ATTR.node] === "gate" && span.attributes[ATTR.outcome] != null) {
    const passed = span.attributes[ATTR.outcome] === "passed";
    if (passed) return { text: i18n.t("verdict.gatePassed"), passed };
    const count = round
      ? [round.content, round.citations, round.verify].reduce((sum, review) => sum + (review?.errors.length ?? 0), 0)
      : 0;
    return { text: i18n.t("verdict.gateFailed", { findings: findings(count) }), passed };
  }
  const reviewer = REVIEWERS[String(span.attributes[ATTR.agent] ?? "")];
  const review = reviewer && round ? reviewer.pick(round) : null;
  if (!reviewer || !review) return null;
  return {
    text: i18n.t("verdict.reviewer", {
      reviewer: i18n.t(`verdict.${reviewer.label}`),
      result: review.passed
        ? i18n.t("verdict.passed")
        : i18n.t("verdict.failed", { findings: findings(review.errors.length) }),
    }),
    passed: review.passed,
  };
}
