import { useTranslation } from "react-i18next";
import { Link } from "@tanstack/react-router";
import { useAgentLogin, useIntake, useRunDetail } from "../api/hooks";
import type { BookSummary } from "../api/models";
import { AssetTasks } from "../components/book/AssetTasks";
import { ControlBar } from "../components/book/ControlBar";
import { LoopDiagram } from "../components/book/LoopDiagram";
import { YourTurnPanel } from "../components/book/YourTurnPanel";
import { Panel } from "../components/ui/Panel";
import { Alert, AlertDescription } from "../components/ui/alert";
import { ENGLISH_NAME_PATTERN } from "../lib/bookId";
import { currentStep, overviewPhases, yourTurnItems } from "../lib/bookOverview";
import { SECTION_LABELS, bookSettingsLink, runLink } from "../lib/router";

/**
 * 本の概要（ハブ。#358、docs/design/ui.md 3・5・6 節）：題と Start・Stop、あなたの番、ループの図とフェーズごとの要約。
 * 決め方は lib/bookOverview.ts にあり、ここは並べて描くだけ。
 */
export function BookPage({ summary, reload }: { summary: BookSummary; reload: () => void }) {
  const { t } = useTranslation();
  const { book, status } = summary;
  const { data: intake } = useIntake(book.id);
  const { data: login } = useAgentLogin();
  const latest = status?.latest_run;
  // 動いている実行の今のノード（図の役を光らせる）。止まっていれば読まない
  const runningId = status?.alive && latest ? latest.run_id : null;
  const { data: detail } = useRunDetail(book.id, runningId);

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div>
        <h1 className="text-foreground text-xl font-semibold">{book.name}</h1>
        <p className="text-muted-foreground font-mono text-[11px]">{book.root}</p>
      </div>
      {!ENGLISH_NAME_PATTERN.test(book.id) && (
        <Alert role="status" data-book-id-notice>
          <AlertDescription>
            {t("bookPage.idNotice", { id: book.id })}{" "}
            <Link {...bookSettingsLink(book.id)} className="text-primary underline">
              {SECTION_LABELS.bookSettings}
            </Link>
            {t("bookPage.idNoticeAfter")}
          </AlertDescription>
        </Alert>
      )}
      <ControlBar summary={summary} onChange={reload} />
      <YourTurnPanel items={yourTurnItems(summary, login?.state ?? null)} />
      <LoopDiagram
        phases={overviewPhases(summary, intake)}
        step={currentStep(detail)}
        traceLink={runningId ? runLink(book.id, runningId, "trace") : undefined}
      />
      {/* あなたの番の「素材を置く」から飛んでくる場所 */}
      <div id="assets" className="scroll-mt-4">
        <AssetTasks assets={summary.assets ?? []} />
      </div>
      {latest?.error && (
        <Panel title={t("bookPage.latestError")}>
          <pre className="text-destructive font-mono text-[12px] whitespace-pre-wrap">{latest.error}</pre>
        </Panel>
      )}
    </div>
  );
}
