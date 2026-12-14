import { useTranslation } from "react-i18next";
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { useState } from "react";
import { useAgentLogin, useIntake, useRunDetail, useDailyUsage, useStatus } from "../api/hooks";
import type { BookSummary } from "../api/models";
import { AssetTasks } from "../components/book/AssetTasks";
import { BookKpis, ChapterStatusPanel, DeliveryPanel, PhaseStrip } from "../components/book/BookConsole";
import { ControlBar } from "../components/book/ControlBar";
import { LoopDiagram } from "../components/book/LoopDiagram";
import { YourTurnPanel } from "../components/book/YourTurnPanel";
import { Panel } from "../components/ui/Panel";
import { Alert, AlertDescription } from "../components/ui/alert";
import { ENGLISH_NAME_PATTERN } from "../lib/bookId";
import { backupText } from "../lib/statusBoard";
import { bookCost, chapterBreakdown, chapterHighlights, firstPassRate, publishedFacts } from "../lib/bookConsole";
import { currentStep, overviewPhases, yourTurnItems } from "../lib/bookOverview";
import { SECTION_LABELS, bookSettingsLink, chaptersLink, releasesLink, runLink } from "../lib/router";

const CHAPTER_ROWS = 6;

/**
 * 本の Overview（#513、ADR 0101。#358 のハブを置き換える）：AWS のコンソールのサービスのトップにならい、
 * 1 行のフェーズの帯 → 数字の欄 → 章の様子・あなたの番・配布 の順に「今どうなっていて、次に何をするか」を 1 枚で見せる。
 * ループの詳しい図はたたんでおく。決め方は lib/bookOverview.ts と lib/bookConsole.ts。
 */
export function BookPage({ summary, reload }: { summary: BookSummary; reload: () => void }) {
  const { t } = useTranslation();
  const { book, status, writing, revisions } = summary;
  const { data: intake } = useIntake(book.id);
  const { data: login } = useAgentLogin();
  const { data: board } = useStatus();
  const [now] = useState(() => new Date());
  const { data: usage } = useDailyUsage(now);
  const latest = status?.latest_run;
  // 動いている実行の今のノード（図の役を光らせる）。止まっていれば読まない
  const runningId = status?.alive && latest ? latest.run_id : null;
  const { data: detail } = useRunDetail(book.id, runningId);

  const phases = overviewPhases(summary, intake);
  const yourTurn = yourTurnItems(summary, login?.state ?? null);
  const chapters = writing?.chapters ?? [];
  const breakdown = chapterBreakdown(chapters);
  const row = board?.items.find((item) => item.book_id === book.id);

  return (
    <div className="mx-auto max-w-7xl space-y-4">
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
      <PhaseStrip phases={phases} writing={writing} revisionsYours={revisions?.yours ?? 0} />
      <BookKpis
        breakdown={breakdown}
        yourTurn={yourTurn.length}
        firstYourTurn={yourTurn[0]?.title ?? null}
        firstPass={firstPassRate(chapters)}
        cost={bookCost(usage?.days ?? [], book.id, now, breakdown.passed)}
      />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <ChapterStatusPanel
          bookId={book.id}
          rows={chapterHighlights(chapters, CHAPTER_ROWS)}
          moreLink={chaptersLink(book.id)}
          moreLabel={SECTION_LABELS.chapters}
        />
        <div className="space-y-4">
          <YourTurnPanel items={yourTurn} />
          <DeliveryPanel
            published={publishedFacts(row?.publish ?? [])}
            backupLabel={row ? backupText(row.backup) : null}
            moreLink={releasesLink(book.id)}
            moreLabel={SECTION_LABELS.releases}
          />
        </div>
      </div>
      {/* あなたの番の「素材を置く」から飛んでくる場所 */}
      <div id="assets" className="scroll-mt-4">
        <AssetTasks assets={summary.assets ?? []} />
      </div>
      {latest?.error && (
        <Panel title={t("bookPage.latestError")}>
          <pre className="text-destructive font-mono text-[12px] whitespace-pre-wrap">{latest.error}</pre>
        </Panel>
      )}
      <details className="group">
        <summary className="text-foreground hover:text-primary flex cursor-pointer list-none items-center gap-1.5 text-[13px] font-semibold">
          <ChevronRight aria-hidden="true" size={14} className="transition group-open:rotate-90" />
          {t("loop.details")}
          <span className="text-muted-foreground font-normal">{t("loop.detailsAbout")}</span>
        </summary>
        <div className="mt-3">
          <LoopDiagram
            phases={phases}
            step={currentStep(detail)}
            traceLink={runningId ? runLink(book.id, runningId, "trace") : undefined}
          />
        </div>
      </details>
    </div>
  );
}
