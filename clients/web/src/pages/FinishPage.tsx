import { noteText } from "../i18n/vocab";
import { useTranslation } from "react-i18next";
import { CheckCircle2 } from "lucide-react";
import { useFinish } from "../api/hooks";
import type { BookSummary, FinishFinding } from "../api/models";
import { LedgerCandidates } from "../components/LedgerCandidates";
import { Pill } from "../components/ui/StatusBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDateTime } from "../lib/format";
import { Link } from "@tanstack/react-router";
import { SECTION_LABELS, revisionsLink } from "../lib/router";

/** 仕上げ：報告を読む。人には返さないので、ここで決めることはない（#41）。
 *  仕上げのグラフは、部ごとの一貫性レビューと図のレビュー → 全体を照らすレビュー → 仕上げエージェント
 *  （表記・用語・言い回し・図だけを直す）→ 機械の検査、の順に動き、報告を作って修正のフェーズに入る。
 *  判断の要る指摘は、修正項目の候補になる。 */
export function FinishPage({ summary }: { summary: BookSummary }) {
  const { t } = useTranslation();
  const bookId = summary.book.id;
  const { data: info, error } = useFinish(bookId);

  const report = info?.report;
  const polishing = summary.status?.alive && summary.status.graph === "finish";

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div>
        <h1 className="text-foreground text-[22px] font-semibold">{SECTION_LABELS.finish}</h1>
        <p className="text-muted-foreground mt-1 text-[13px]">{t("finish.about")}</p>
      </div>
      {error && <div className="bg-destructive/10 text-destructive rounded-xl px-4 py-2 text-[13px]">{error}</div>}

      {!report && polishing && <EmptyState title={t("finish.now")}>{t("finish.nowHint")}</EmptyState>}
      {!report && !polishing && <EmptyState title={t("finish.notYet")}>{t("finish.notYetHint")}</EmptyState>}

      {report && (
        <>
          {info?.state.status === "pending" ? (
            <Panel title={t("finish.again")}>
              <p className="text-muted-foreground text-[13px]">
                {t("finish.againHint", { time: formatDateTime(report.created_at) })}
              </p>
            </Panel>
          ) : (
            <Finished completedAt={info?.state.completed_at ?? undefined} bookId={bookId} />
          )}

          <Panel title={t("finish.human", { count: report.human.length })}>
            {report.human.length === 0 ? (
              <div className="text-muted-foreground text-[13px]">{t("finish.noHuman")}</div>
            ) : (
              <>
                <p className="text-muted-foreground mb-3 text-[12.5px]">{t("finish.humanHint")}</p>
                <FindingList findings={report.human} />
              </>
            )}
          </Panel>

          <Panel title={t("finish.automatic", { count: report.automatic.length })}>
            {report.automatic.length === 0 ? (
              <div className="text-muted-foreground text-[13px]">{t("finish.noAutomatic")}</div>
            ) : (
              <ul className="space-y-2 text-[13px]">
                {report.automatic.map((finding, index) => {
                  const result = report.finisher.results?.find((item) => item.finding === index);
                  return (
                    <li key={index} className="bg-muted rounded-lg p-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <Pill tone={result?.done ? "lime" : "amber"}>
                          {result?.done ? t("finish.fixed") : t("finish.notFixed")}
                        </Pill>
                        <Pill>{finding.kind}</Pill>
                        <span className="text-muted-foreground">
                          {t("finish.where", {
                            pages: finding.pages.join(t("finish.pageSeparator")),
                            location: finding.location,
                          })}
                        </span>
                      </div>
                      <div className="text-foreground mt-1">{finding.problem}</div>
                      {result && <div className="text-muted-foreground mt-1">{result.note}</div>}
                    </li>
                  );
                })}
              </ul>
            )}
            {info?.diff && (
              <details className="mt-3">
                <summary className="text-primary cursor-pointer text-[12.5px]">{t("finish.diff")}</summary>
                <pre className="bg-inset text-foreground mt-2 max-h-96 overflow-auto rounded-lg p-3 font-mono text-[11.5px] whitespace-pre">
                  {info.diff}
                </pre>
              </details>
            )}
          </Panel>

          <Panel title={t("finish.checks")}>
            <div className="text-foreground text-[13px]">{report.checks.summary}</div>
            {(report.checks.problems ?? []).length === 0 ? (
              <div className="text-success mt-1 text-[13px]">{t("finish.noProblems")}</div>
            ) : (
              <ul className="text-warning mt-2 list-disc space-y-0.5 pl-5 text-[12.5px]">
                {report.checks.problems?.map((problem, index) => (
                  <li key={index}>{problem}</li>
                ))}
              </ul>
            )}
          </Panel>

          <Panel title={t("finish.more")}>
            <div className="text-foreground space-y-3 text-[13px]">
              <Section title={t("finish.needsHuman", { count: report.needs_human_chapters.length })}>
                {report.needs_human_chapters.map((chapter) => (
                  <li key={chapter.id}>
                    {t("finish.chapterNote", { id: chapter.id, title: chapter.title, note: noteText(chapter) })}
                  </li>
                ))}
              </Section>
              <Section title={t("finish.assumptions", { count: report.assumptions.length })}>
                {report.assumptions.map((assumption, index) => (
                  <li key={index}>{assumption}</li>
                ))}
              </Section>
              <Section title={t("finish.limitations", { count: report.limitations.length })}>
                {report.limitations.map((limitation, index) => (
                  <li key={index}>{limitation}</li>
                ))}
              </Section>
              <div className="text-muted-foreground">
                {t("finish.ledger", { count: report.ledger.candidates ?? report.ledger.added ?? 0 })}
                {report.ledger.conflicts ? t("finish.ledgerConflicts", { count: report.ledger.conflicts }) : ""}
                {t("overview.period")}
                {report.ledger_conflicts && t("finish.ledgerConflictsFile")}
              </div>
            </div>
          </Panel>

          <LedgerCandidates bookId={bookId} />

          <Panel title={t("finish.reviews")}>
            <ul className="space-y-2 text-[13px]">
              {report.reviews.map((review) => (
                <li key={review.name}>
                  <div className="text-foreground font-medium">
                    {t("finish.review", { title: review.title, count: review.findings.length })}
                  </div>
                  <div className="text-muted-foreground">{review.summary}</div>
                </li>
              ))}
            </ul>
            <div className="text-muted-foreground mt-3 text-[11.5px]">
              {t("finish.createdAt", { time: formatDateTime(report.created_at) })}
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="text-foreground font-medium">{title}</div>
      <ul className="text-muted-foreground mt-1 list-disc space-y-0.5 pl-5">{children}</ul>
    </div>
  );
}

function FindingList({ findings }: { findings: FinishFinding[] }) {
  const { t } = useTranslation();
  return (
    <ul className="space-y-2 text-[13px]">
      {findings.map((finding, index) => (
        <li key={index} className="bg-muted rounded-lg p-3">
          <div className="text-muted-foreground">
            {t("finish.where", { pages: finding.pages.join(t("finish.pageSeparator")), location: finding.location })}
          </div>
          <div className="text-foreground mt-1">{finding.problem}</div>
          <div className="text-muted-foreground mt-1">{t("finish.fix", { fix: finding.fix })}</div>
        </li>
      ))}
    </ul>
  );
}

function Finished({ completedAt, bookId }: { completedAt?: string; bookId: string }) {
  const { t } = useTranslation();
  return (
    <Panel title={t("finish.done")}>
      <div className="text-success flex flex-wrap items-center gap-2 text-[13px]">
        <CheckCircle2 size={16} />
        {completedAt ? t("finish.doneAt", { time: formatDateTime(completedAt) }) : t("finish.doneNow")}
        {t("finish.doneHint")}
        <Link className="text-primary hover:underline" {...revisionsLink(bookId)}>
          {t("finish.openRevisions")}
        </Link>
      </div>
    </Panel>
  );
}
