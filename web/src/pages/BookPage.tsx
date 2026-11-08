import { ArrowRight, CheckCircle2, CircleDashed, FileText, MessagesSquare, PenLine, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { IntakeState, BookSummary } from "../api/types";
import { ControlBar } from "../components/book/ControlBar";
import { statusLabel } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { formatDateTime } from "../lib/format";
import { bookHref, docsHref, runHref } from "../lib/router";

/** 本のトップ：4 つのフェーズ（要件定義 → 計画 → 実行 → 仕上げ）と、Start・Stop。 */
export function BookPage({ summary, reload }: { summary: BookSummary; reload: () => void }) {
  const { book, status } = summary;
  const [intake, setIntake] = useState<IntakeState | null>(null);

  useEffect(() => {
    api
      .intake(book.id)
      .then(setIntake)
      .catch(() => setIntake(null));
  }, [book.id]);

  const committed = (intake?.versions.length ?? 0) > 0;
  const latest = status?.latest_run;

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">{book.name}</h1>
        <p className="font-mono text-[11px] text-slate-500">{book.root}</p>
      </div>
      <ControlBar summary={summary} onChange={reload} />
      <div className="grid gap-4 md:grid-cols-2">
        <PhaseCard
          step="1"
          title="要件定義"
          done={committed}
          icon={MessagesSquare}
          href={bookHref(book.id, "intake")}
          action={committed ? "要件書を見る・変える" : "要件定義を始める"}
        >
          {committed
            ? `要件書の版 ${intake?.versions.at(-1)?.number}（${formatDateTime(intake?.versions.at(-1)?.committed_at)}）`
            : "エージェントと対話して要件書を作ります。「作る」で計画が始まります。"}
        </PhaseCard>
        <PhaseCard
          step="2"
          title="計画"
          done={latest?.status === "completed"}
          icon={FileText}
          href={
            latest?.status === "completed"
              ? docsHref(book.id)
              : latest
                ? runHref(book.id, latest.run_id)
                : bookHref(book.id, "runs")
          }
          action={latest?.status === "completed" ? "設計書を見る" : latest ? "動いている様子を見る" : "実行の一覧"}
        >
          {latest
            ? latestText(latest)
            : !committed
              ? "要件書を作ると始まります。"
              : "まだ始まっていません。Start で始めます。"}
        </PhaseCard>
        <PhaseCard step="3" title="実行" done={false} icon={PenLine} action="これから作ります">
          章ごとに執筆し、内容の精査と出典の確認に合格するまで直します。図は HTML で書いて PNG にします。
        </PhaseCard>
        <PhaseCard step="4" title="仕上げ" done={false} icon={Sparkles} action="これから作ります">
          一貫性のレビューと図のレビューを並べて 1 回。章をまたぐ食い違いは、あなたが判断します。
        </PhaseCard>
      </div>
      {latest?.error && (
        <Card title="いちばん新しい実行のエラー">
          <pre className="font-mono text-[12px] whitespace-pre-wrap text-rose-200">{latest.error}</pre>
        </Card>
      )}
    </div>
  );
}

type LatestRun = NonNullable<NonNullable<BookSummary["status"]>["latest_run"]>;

function latestText(latest: LatestRun): string {
  const graph = latest.graph_label || latest.graph;
  const parts = [`${graph}：${statusLabel(latest.status)}`];
  if (latest.outcome_label) parts.push(`（${latest.outcome_label}）`);
  if (latest.wait_until) parts.push(`（${formatDateTime(latest.wait_until)} まで待ち）`);
  return parts.join("");
}

function PhaseCard(props: {
  step: string;
  title: string;
  done: boolean;
  icon: typeof MessagesSquare;
  href?: string; // ない＝まだ作っていないフェーズ
  action: string;
  children: React.ReactNode;
}) {
  const { step, title, done, icon: Icon, href, action, children } = props;
  if (!href) {
    return (
      <div className="glass flex flex-col gap-3 rounded-2xl p-4 opacity-60">
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-white/5 text-slate-500">
            <Icon size={18} />
          </div>
          <div className="flex-1">
            <div className="text-[11px] text-slate-500">フェーズ {step}</div>
            <div className="text-[15px] font-semibold text-slate-300">{title}</div>
          </div>
          <CircleDashed size={18} className="text-slate-600" />
        </div>
        <div className="text-[13px] leading-relaxed text-slate-500">{children}</div>
        <div className="text-[12px] text-slate-500">{action}</div>
      </div>
    );
  }
  return (
    <a
      href={href}
      className="glass group flex flex-col gap-3 rounded-2xl p-4 transition hover:ring-1 hover:ring-cyan-400/30"
    >
      <div className="flex items-center gap-3">
        <div className="grid h-9 w-9 place-items-center rounded-xl bg-cyan-400/10 text-cyan-300">
          <Icon size={18} />
        </div>
        <div className="flex-1">
          <div className="text-[11px] text-slate-500">フェーズ {step}</div>
          <div className="text-[15px] font-semibold text-slate-100">{title}</div>
        </div>
        {done ? (
          <CheckCircle2 size={18} className="text-lime-300" />
        ) : (
          <CircleDashed size={18} className="text-slate-500" />
        )}
      </div>
      <div className="text-[13px] leading-relaxed text-slate-400">{children}</div>
      <div className="flex items-center gap-1 text-[12px] text-cyan-300">
        {action} <ArrowRight size={13} className="transition group-hover:translate-x-0.5" />
      </div>
    </a>
  );
}
