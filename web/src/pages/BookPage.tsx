import {
  ArrowRight,
  CheckCircle2,
  CircleDashed,
  FileText,
  MessagesSquare,
  PenLine,
  Sparkles,
  Wrench,
} from "lucide-react";
import { useIntake } from "../api/hooks";
import type { BookSummary } from "../api/models";
import { AssetTasks } from "../components/book/AssetTasks";
import { ControlBar } from "../components/book/ControlBar";
import { statusLabel } from "../components/ui/StatusBadge";
import { Panel } from "../components/ui/Panel";
import { Alert, AlertDescription } from "../components/ui/alert";
import { ENGLISH_NAME_PATTERN } from "../lib/bookId";
import { formatDateTime } from "../lib/format";
import { Link } from "@tanstack/react-router";
import {
  type PageLink,
  bookSettingsLink,
  documentsLink,
  finishLink,
  intakeLink,
  revisionsLink,
  runLink,
  runsLink,
} from "../lib/router";

/** 本のトップ：5 つのフェーズ（要件定義 → 計画 → 実行 → 仕上げ → 修正）と、Start・Stop。 */
export function BookPage({ summary, reload }: { summary: BookSummary; reload: () => void }) {
  const { book, status, writing, revisions } = summary;
  const { data: intake } = useIntake(book.id);

  const committed = (intake?.versions.length ?? 0) > 0;
  const latest = status?.latest_run;
  // 見ているグラフ（最後に Start したもの）の実行だけが latest に入る
  const planRun = status?.graph === "plan" ? latest : null;
  const writeRun = status?.graph === "write" ? latest : null;
  const planned = status?.next_graph !== "plan" && !!status?.design_version;
  const writtenAll = !!writing && writing.chapters.length > 0 && writing.counts.todo === 0;
  // 仕上げのグラフが終わったら修正のフェーズ（awaiting_human は前の作りの名残。仕上げ済みとして扱う）
  const finishStatus = summary.finish?.status;
  const finished = finishStatus === "completed" || finishStatus === "awaiting_human";

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">{book.name}</h1>
        <p className="text-muted-foreground font-mono text-[11px]">{book.root}</p>
      </div>
      {!ENGLISH_NAME_PATTERN.test(book.id) && (
        <Alert role="status" data-book-id-notice>
          <AlertDescription>
            フォルダ名（books/{book.id}/）が英語の名前になっていません。{" "}
            <Link {...bookSettingsLink(book.id)} className="text-cyan-300 underline">
              本の設定
            </Link>
            で英語の名前に移せます。
          </AlertDescription>
        </Alert>
      )}
      <ControlBar summary={summary} onChange={reload} />
      <AssetTasks assets={summary.assets ?? []} />
      <div className="grid gap-4 md:grid-cols-2">
        <PhaseCard
          step="1"
          title="要件定義"
          done={committed}
          icon={MessagesSquare}
          link={intakeLink(book.id)}
          action={committed ? "要件書を見る・変える" : "要件定義を始める"}
        >
          {committed
            ? `要件書のバージョン ${intake?.versions.at(-1)?.number}（${formatDateTime(intake?.versions.at(-1)?.committed_at)}）`
            : "エージェントと対話して要件書を作ります。「作る」で計画が始まります。"}
        </PhaseCard>
        <PhaseCard
          step="2"
          title="計画"
          done={planned}
          icon={FileText}
          link={planned ? documentsLink(book.id) : planRun ? runLink(book.id, planRun.run_id) : runsLink(book.id)}
          action={planned ? "設計書を見る" : planRun ? "動いている様子を見る" : "実行の一覧"}
        >
          {planRun && !planned
            ? latestText(planRun)
            : planned
              ? `設計書 ${status?.design_version ?? ""} が確定しています。` +
                (writing ? "" : "続けて実行が始まります。")
              : !committed
                ? "要件書を作ると始まります。"
                : "まだ始まっていません。Start で始めます。"}
        </PhaseCard>
        <PhaseCard
          step="3"
          title="実行"
          // 取り込んだ本のように実行の記録がなくても、全章を書き終えていれば済み
          done={
            !!writing &&
            writing.chapters.length > 0 &&
            writing.counts.todo === 0 &&
            (!writeRun || writeRun.status === "completed")
          }
          icon={PenLine}
          link={writeRun ? runLink(book.id, writeRun.run_id) : planned ? runsLink(book.id) : undefined}
          action={
            writeRun
              ? "動いている様子を見る"
              : writtenAll
                ? "実行の一覧を見る"
                : planned
                  ? "計画のあとに続けて始まります"
                  : "計画のあとに始めます"
          }
        >
          {writing ? writingText(writing) : "章ごとに執筆し、内容の検査と出典の検査に合格するまで直します。"}
          {writeRun && <div className="text-muted-foreground mt-1">{latestText(writeRun)}</div>}
        </PhaseCard>
        <PhaseCard
          step="4"
          title="仕上げ"
          done={finished}
          icon={Sparkles}
          link={writtenAll ? finishLink(book.id) : undefined}
          action={finished ? "報告を見る" : writtenAll ? "実行のあとに続けて始まります" : "実行のあとに始めます"}
        >
          {finished
            ? "仕上げました。ここからは修正のフェーズです。"
            : "本を部ごとに通して読み、表記・用語・言い回し・図をそろえます。章をまたぐ食い違いは直さず、修正項目にします。"}
        </PhaseCard>
        <PhaseCard
          step="5"
          title="修正"
          done={false}
          icon={Wrench}
          link={writing ? revisionsLink(book.id) : undefined}
          action={writing ? "修正項目を見る・足す" : "実行のあとに使えます"}
        >
          {revisions
            ? revisionText(revisions)
            : "あなたの指摘・読者のフィードバック・機械の検査を修正項目にして、直し続けます。"}
        </PhaseCard>
      </div>
      {latest?.error && (
        <Panel title="いちばん新しい実行のエラー">
          <pre className="font-mono text-[12px] whitespace-pre-wrap text-rose-200">{latest.error}</pre>
        </Panel>
      )}
    </div>
  );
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
  link?: PageLink; // ない＝まだ作っていないフェーズ
  action: string;
  children: React.ReactNode;
}) {
  const { step, title, done, icon: Icon, link, action, children } = props;
  if (!link) {
    return (
      <div className="border-border flex flex-col gap-3 rounded-2xl border border-dashed p-4">
        <div className="flex items-center gap-3">
          <div className="text-muted-foreground grid h-9 w-9 place-items-center rounded-xl bg-white/5">
            <Icon size={18} />
          </div>
          <div className="flex-1">
            <div className="text-muted-foreground text-[11px]">フェーズ {step}</div>
            <div className="text-[15px] font-semibold text-slate-300">{title}</div>
          </div>
          <CircleDashed size={18} className="text-muted-foreground" />
        </div>
        <div className="text-muted-foreground text-[13px] leading-relaxed">{children}</div>
        <div className="text-muted-foreground text-[12px]">{action}</div>
      </div>
    );
  }
  return (
    <Link
      {...link}
      className="glass group flex flex-col gap-3 rounded-2xl p-4 transition hover:ring-1 hover:ring-cyan-400/30"
    >
      <div className="flex items-center gap-3">
        <div className="grid h-9 w-9 place-items-center rounded-xl bg-cyan-400/10 text-cyan-300">
          <Icon size={18} />
        </div>
        <div className="flex-1">
          <div className="text-muted-foreground text-[11px]">フェーズ {step}</div>
          <div className="text-[15px] font-semibold text-slate-100">{title}</div>
        </div>
        {done ? (
          <CheckCircle2 size={18} className="text-lime-300" />
        ) : (
          <CircleDashed size={18} className="text-muted-foreground" />
        )}
      </div>
      <div className="text-[13px] leading-relaxed text-slate-400">{children}</div>
      <div className="flex items-center gap-1 text-[12px] text-cyan-300">
        {action} <ArrowRight size={13} className="transition group-hover:translate-x-0.5" />
      </div>
    </Link>
  );
}
