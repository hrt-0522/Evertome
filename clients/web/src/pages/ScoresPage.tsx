import { useTranslation } from "react-i18next";
import type { BookSummary } from "../api/models";
import { EvaluationPanel } from "../components/book/EvaluationPanel";
import { SECTION_LABELS } from "../lib/router";

/**
 * 採点（評価の基盤。#511、ADR 0099）。書き出した本を機械が採点した結果と、公開の条件。
 * 前は成果物のページの中にあった。仕上げ・修正はループの中の確かめなので生成の基盤に置き、
 * ここは外から点を付けるものだけにする（ADR 0038）
 */
export function ScoresPage({ summary }: { summary: BookSummary }) {
  const { t } = useTranslation();
  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="text-foreground text-[22px] font-semibold">{SECTION_LABELS.scores}</h1>
        <p className="text-muted-foreground mt-1 text-[13px]">{t("scores.about")}</p>
      </div>
      <EvaluationPanel book={summary.book} />
    </div>
  );
}
