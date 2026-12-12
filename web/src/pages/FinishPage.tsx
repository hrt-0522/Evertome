import { CheckCircle2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { BookSummary, FinishFinding, FinishInfo } from "../api/types";
import { LedgerCandidates } from "../components/LedgerCandidates";
import { Pill } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDateTime } from "../lib/format";
import { Link } from "@tanstack/react-router";
import { revisionsLink } from "../lib/router";
import { useReloadOn } from "../api/useEvents";

/** 仕上げ：報告を読む。人には返さないので、ここで決めることはない（#41）。
 *  仕上げのグラフは、部ごとの一貫性レビューと図のレビュー → 全体を照らすレビュー → 仕上げエージェント
 *  （表記・用語・言い回し・図だけを直す）→ 機械の検査、の順に動き、報告を作って修正のフェーズに入る。
 *  判断の要る指摘は、修正項目の候補になる。 */
export function FinishPage({ summary }: { summary: BookSummary }) {
  const bookId = summary.book.id;
  const [info, setInfo] = useState<FinishInfo | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api
      .finish(bookId)
      .then((value) => {
        setInfo(value);
        setError(null);
      })
      .catch((caught) => setError(String(caught)));
  }, [bookId]);

  useEffect(() => {
    load();
  }, [load]);
  useReloadOn({ bookId, types: ["book.updated", "run.updated", "loop.changed"] }, load);

  const report = info?.report;

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div>
        <h1 className="text-[22px] font-semibold text-slate-50">仕上げ</h1>
        <p className="mt-1 text-[13px] text-slate-400">
          本を部ごとに通して読み、表記・用語・言い回し・図をそろえます。内容の正しさは実行フェーズで確かめ済みなので、ここでは見直しません。章をまたぐ食い違いは直さず、あなたが判断します。
        </p>
      </div>
      {error && <div className="rounded-xl bg-rose-500/10 px-4 py-2 text-[13px] text-rose-200">{error}</div>}

      {!report && (
        <EmptyState title="まだ仕上げていません">
          全章を書き終えたら、「状態と操作」の「仕上げを始める」で始まります。終わると、ここに報告が出ます。
        </EmptyState>
      )}

      {report && (
        <>
          <Finished completedAt={info?.state.completed_at ?? undefined} bookId={bookId} />

          <Card title={`あなたが判断する指摘（${report.human.length} 件）`}>
            {report.human.length === 0 ? (
              <div className="text-[13px] text-slate-400">章をまたぐ食い違いは見つかりませんでした。</div>
            ) : (
              <>
                <p className="mb-3 text-[12.5px] text-slate-400">
                  どれも「修正」の一覧に候補として足しました。直すなら、修正のページで採用します。
                </p>
                <FindingList findings={report.human} />
              </>
            )}
          </Card>

          <Card title={`仕上げエージェントが直したこと（${report.automatic.length} 件）`}>
            {report.automatic.length === 0 ? (
              <div className="text-[13px] text-slate-400">直す指摘はありませんでした。</div>
            ) : (
              <ul className="space-y-2 text-[13px]">
                {report.automatic.map((finding, index) => {
                  const result = report.finisher.results?.find((item) => item.finding === index);
                  return (
                    <li key={index} className="rounded-lg bg-white/[0.03] p-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <Pill tone={result?.done ? "lime" : "amber"}>{result?.done ? "直した" : "直さなかった"}</Pill>
                        <Pill>{finding.kind}</Pill>
                        <span className="text-slate-400">
                          {finding.pages.join("、")}　{finding.location}
                        </span>
                      </div>
                      <div className="mt-1 text-slate-200">{finding.problem}</div>
                      {result && <div className="mt-1 text-slate-400">{result.note}</div>}
                    </li>
                  );
                })}
              </ul>
            )}
            {info?.diff && (
              <details className="mt-3">
                <summary className="cursor-pointer text-[12.5px] text-cyan-300">直した差分を見る</summary>
                <pre className="mt-2 max-h-96 overflow-auto rounded-lg bg-black/40 p-3 font-mono text-[11.5px] whitespace-pre text-slate-300">
                  {info.diff}
                </pre>
              </details>
            )}
          </Card>

          <Card title="機械の検査">
            <div className="text-[13px] text-slate-300">{report.checks.summary}</div>
            {(report.checks.problems ?? []).length === 0 ? (
              <div className="mt-1 text-[13px] text-lime-300">問題はありませんでした。</div>
            ) : (
              <ul className="mt-2 list-disc space-y-0.5 pl-5 text-[12.5px] text-amber-200">
                {report.checks.problems?.map((problem, index) => (
                  <li key={index}>{problem}</li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="ほかに見てほしいこと">
            <div className="space-y-3 text-[13px] text-slate-300">
              <Section title={`要確認の章（${report.needs_human_chapters.length}）`}>
                {report.needs_human_chapters.map((chapter) => (
                  <li key={chapter.id}>
                    {chapter.id} {chapter.title}：{chapter.note}
                  </li>
                ))}
              </Section>
              <Section title={`計画で仮定したこと（${report.assumptions.length}）`}>
                {report.assumptions.map((assumption, index) => (
                  <li key={index}>{assumption}</li>
                ))}
              </Section>
              <Section title={`見られなかったこと（${report.limitations.length}）`}>
                {report.limitations.map((limitation, index) => (
                  <li key={index}>{limitation}</li>
                ))}
              </Section>
              <div className="text-slate-400">
                台帳：仕上げで候補を {report.ledger.candidates ?? report.ledger.added ?? 0}{" "}
                件見つけました（下の「決めごと台帳の候補」で承認するまで使いません）
                {report.ledger.conflicts ? `。決定と矛盾して入れなかった候補 ${report.ledger.conflicts} 件` : ""}。
                {report.ledger_conflicts && "台帳と矛盾した候補は write/conflicts.md にあります。"}
              </div>
            </div>
          </Card>

          <LedgerCandidates bookId={bookId} />

          <Card title="レビューごとの所見">
            <ul className="space-y-2 text-[13px]">
              {report.reviews.map((review) => (
                <li key={review.name}>
                  <div className="font-medium text-slate-200">
                    {review.title}（指摘 {review.findings.length} 件）
                  </div>
                  <div className="text-slate-400">{review.summary}</div>
                </li>
              ))}
            </ul>
            <div className="mt-3 text-[11.5px] text-slate-500">
              報告を作った時刻：{formatDateTime(report.created_at)}
            </div>
          </Card>
        </>
      )}
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="font-medium text-slate-200">{title}</div>
      <ul className="mt-1 list-disc space-y-0.5 pl-5 text-slate-400">{children}</ul>
    </div>
  );
}

function FindingList({ findings }: { findings: FinishFinding[] }) {
  return (
    <ul className="space-y-2 text-[13px]">
      {findings.map((finding, index) => (
        <li key={index} className="rounded-lg bg-white/[0.03] p-3">
          <div className="text-slate-400">
            {finding.pages.join("、")}　{finding.location}
          </div>
          <div className="mt-1 text-slate-200">{finding.problem}</div>
          <div className="mt-1 text-slate-400">直し方の案：{finding.fix}</div>
        </li>
      ))}
    </ul>
  );
}

function Finished({ completedAt, bookId }: { completedAt?: string; bookId: string }) {
  return (
    <Card title="仕上げました">
      <div className="flex flex-wrap items-center gap-2 text-[13px] text-lime-300">
        <CheckCircle2 size={16} />
        {completedAt ? `${formatDateTime(completedAt)} に仕上げました。` : "仕上げました。"}
        ここからは修正のフェーズです。判断の要る指摘は修正項目にしたので、「修正」のページで直します。
        <Link className="text-cyan-300 hover:underline" {...revisionsLink(bookId)}>
          修正の一覧を開く
        </Link>
      </div>
    </Card>
  );
}
