import { ArrowLeft, Bot, Hammer, Loader2, Sparkles, User } from "lucide-react";
import { type CSSProperties, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type {
  IntakeActivity,
  IntakeAnswers,
  IntakeEntry,
  IntakeQuestion,
  IntakeState,
  BookSummary,
} from "../api/models";
import { ChangePanel } from "../components/intake/ChangePanel";
import { DraftPanel } from "../components/intake/DraftPanel";
import { readJsonSchema } from "../components/intake/jsonSchema";
import { RequirementsDocument } from "../components/intake/RequirementsDocument";
import { ResourcePanel } from "../components/intake/ResourcePanel";
import { Composer, QuestionCards, useQuestionAnswers } from "../components/intake/QuestionForm";
import { AgentMessage } from "../components/ui/AgentMessage";
import { Panel } from "../components/ui/Panel";
import { type PaneWidthRule, ResizeHandle, usePaneWidth } from "../components/ui/ResizeHandle";
import { formatClock, formatDateTime } from "../lib/format";
import { Link } from "@tanstack/react-router";
import { SECTION_LABELS, bookLink } from "../lib/router";
import { useIntake, useStore } from "../api/hooks";
import { queryKeys } from "../api/queries";

/**
 * 要件定義：左でエージェントと対話し、右で要件書の下書きを見る・直す。
 * 検査を通ったら「作る」で要件書のバージョンを確定し、ループ（計画フェーズ）が始まる。
 */
const DRAFT_WIDTH: PaneWidthRule = {
  storageKey: "textbook-creator.intake.draft.width",
  defaultWidth: 420,
  minWidth: 320,
  maxWidth: 1000,
  maxScreenFraction: 0.6,
};

export function IntakePage({ summary, reload }: { summary: BookSummary; reload: () => void }) {
  const bookId = summary.book.id;
  const spec = summary.intake;
  const intake = useIntake(bookId);
  const state = intake.data;
  const store = useStore();
  const setState = (value: IntakeState) => store(queryKeys.intake(bookId), value);
  const [actionError, setError] = useState<string | null>(null);
  const error = actionError ?? intake.error;
  const [committing, setCommitting] = useState(false);
  const [draftWidth, setDraftWidth] = usePaneWidth(DRAFT_WIDTH);
  const [notice, setNotice] = useState<string | null>(null);
  const [editing, setEditing] = useState(false); // 確定した要件書があっても、対話で変えている途中
  const bottom = useRef<HTMLDivElement>(null);
  const form = useQuestionAnswers(state?.pending_questions ?? NO_QUESTIONS);

  // 会話・考えている様子・仕事が変わったら、知らせで読み直す（queries.ts）
  const load = intake.reload;

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [state?.conversation.length, state?.busy, state?.activity?.count, editing]);

  if (!spec) return <div className="text-muted-foreground text-[13px]">この本には要件定義がありません。</div>;
  if (!state) return <div className="text-muted-foreground text-[13px]">{error ?? "読み込み中…"}</div>;
  const schema = readJsonSchema(spec.schema);

  const committed = state.versions.length > 0;
  const busy = state.busy;

  const answer = async (answers: IntakeAnswers, text: string) => {
    setError(null);
    try {
      await api.answer(bookId, answers, text); // ターンは仕事として裏で動く。様子は状態の busy で見る
      setState(await api.intake(bookId));
    } catch (caught) {
      setError(String(caught));
    }
  };

  const commit = async () => {
    if (
      committed &&
      !window.confirm(
        "新しいバージョンを作ります。設計書がある本では、影響を見積もってから、一部を直すか計画からやり直すかを選びます。よいですか。",
      )
    ) {
      return;
    }
    setCommitting(true);
    setError(null);
    try {
      const result = await api.commit(bookId, state.draft_etag);
      setNotice(
        result.status.graph === "plan"
          ? `要件書のバージョン ${result.version.number} を作りました。ループが始まります。`
          : `要件書のバージョン ${result.version.number} を作りました。影響を見積もっています。`,
      );
      setEditing(false);
      load();
      reload();
    } catch (caught) {
      setError(String(caught));
    } finally {
      setCommitting(false);
    }
  };

  const latestVersion = state.versions.at(-1);
  const unchanged = committed && JSON.stringify(state.committed) === JSON.stringify(state.draft);
  const change = state.change ?? null;
  const assessing = change?.status === "assessing" || change?.status === "applying";
  const changePanel = change && (
    <ChangePanel
      bookId={bookId}
      change={change}
      onChanged={() => {
        load();
        reload();
      }}
    />
  );
  if (committed && state.committed && latestVersion && !editing && (!busy || assessing)) {
    return (
      <div className="mx-auto max-w-7xl space-y-4">
        {notice && <Notice text={notice} bookId={bookId} />}
        {changePanel}
        <RequirementsDocument
          title={spec.title}
          schema={schema}
          requirements={state.committed}
          version={latestVersion.number}
          committedAt={latestVersion.committed_at}
          pendingChanges={!unchanged}
          onEdit={() => {
            setNotice(null);
            setEditing(true);
          }}
        />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl">
      {committed && (
        <button
          type="button"
          onClick={() => setEditing(false)}
          className="mb-3 inline-flex items-center gap-1.5 text-[12px] text-slate-400 hover:text-cyan-200"
        >
          <ArrowLeft size={13} /> 確定した要件書に戻る
        </button>
      )}
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">{SECTION_LABELS.intake}</h1>
          <p className="text-muted-foreground text-[13px]">
            エージェントの質問に答えていくと、右の{spec.title}ができていきます。
            {committed &&
              ` 確定したバージョン：${state.versions.length}（最新 ${formatDateTime(state.versions.at(-1)?.committed_at)}）`}
          </p>
        </div>
        <button
          type="button"
          onClick={commit}
          disabled={!state.can_commit || busy || committing || unchanged}
          title={unchanged ? "確定したバージョンから変わっていません" : undefined}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-violet-400 px-5 py-2.5 text-[14px] font-bold text-slate-950 shadow-[0_0_24px_rgba(34,211,238,0.25)] hover:brightness-110 disabled:cursor-not-allowed disabled:from-slate-700 disabled:to-slate-700 disabled:text-slate-400 disabled:shadow-none"
        >
          {committing ? <Loader2 size={16} className="animate-spin" /> : <Hammer size={16} />}
          {committed ? "この内容で新しいバージョンを作る" : "作る"}
        </button>
      </div>
      {notice && <Notice text={notice} bookId={bookId} />}
      {(error || state.error) && (
        <div className="mb-4 rounded-xl bg-rose-500/10 px-4 py-2.5 text-[13px] text-rose-200 ring-1 ring-rose-400/30">
          {error ?? state.error}
        </div>
      )}
      <div
        style={{ "--draft-width": `${draftWidth}px` } as CSSProperties}
        className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_min(var(--draft-width),60%)]"
      >
        <Panel title="対話" bodyClassName="flex h-[calc(100vh-200px)] min-h-[420px] flex-col">
          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 py-4">
            {state.conversation.map((entry, index) => (
              <Message key={`${entry.time}-${index}`} entry={entry} />
            ))}
            {busy ? <Thinking activity={state.activity} /> : <QuestionCards form={form} disabled={busy} />}
            <div ref={bottom} />
          </div>
          <div className="border-t border-white/5 px-4 py-3">
            <ResourcePanel bookId={bookId} resources={state.resources ?? []} onChange={setState} />
            <Composer form={form} disabled={busy} onSubmit={answer} />
          </div>
        </Panel>
        <div className="relative min-w-0">
          <ResizeHandle
            rule={DRAFT_WIDTH}
            width={draftWidth}
            onResize={setDraftWidth}
            side="left"
            label="要件書の欄の幅を変える"
            inGap
            className="hidden xl:block"
          />
          <Panel title={spec.title} bodyClassName="h-[calc(100vh-200px)] min-h-[420px] overflow-y-auto p-4">
            <DraftPanel
              schema={schema}
              draft={state.draft}
              problems={state.problems}
              disabled={busy}
              onSave={async (draft) => setState(await api.editDraft(bookId, draft, state.draft_etag))}
            />
          </Panel>
        </div>
      </div>
    </div>
  );
}

function Notice({ text, bookId }: { text: string; bookId: string }) {
  return (
    <div className="mb-4 flex items-center justify-between rounded-xl bg-lime-400/10 px-4 py-2.5 text-[13px] text-lime-100 ring-1 ring-lime-400/30">
      {text}
      <Link {...bookLink(bookId)} className="font-semibold text-lime-200 underline-offset-2 hover:underline">
        概要を見る →
      </Link>
    </div>
  );
}

const NO_QUESTIONS: IntakeQuestion[] = [];

/** 考えている最中：経過時間と、エージェントが今していること（検索・読んでいるページ）。 */
function Thinking({ activity }: { activity: IntakeActivity | null }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const started = activity?.started_at ? Date.parse(activity.started_at) : null;
  const seconds = started ? Math.max(0, Math.round((now - started) / 1000)) : null;
  const steps = activity?.steps ?? [];
  const hidden = (activity?.count ?? 0) - steps.length;
  return (
    <div className="rounded-xl bg-cyan-400/[0.04] p-3 ring-1 ring-cyan-400/15">
      <div className="flex items-center gap-2 text-[13px] text-cyan-200">
        <Sparkles size={14} className="blink" />
        {steps.some((step) => step.who === "調査") ? "調査エージェントが調べています" : "エージェントが考えています"}
        {seconds !== null && <span className="font-mono text-[11px] text-cyan-300/70">{seconds} 秒</span>}
      </div>
      {steps.length > 0 && (
        <ul className="mt-2 space-y-1 text-[12px] text-slate-400">
          {hidden > 0 && <li className="text-muted-foreground">…ほか {hidden} 件</li>}
          {steps.map((step, index) => (
            <li key={`${step.time}-${index}`} className="flex gap-2">
              <span className="text-muted-foreground shrink-0 font-mono text-[10px]">{formatClock(step.time)}</span>
              <span className="text-muted-foreground shrink-0">{step.who}</span>
              <span className="truncate">{step.what}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Message({ entry }: { entry: IntakeEntry }) {
  if (entry.role === "system") {
    return <div className="text-muted-foreground text-center text-[12px]">— {entry.text} —</div>;
  }
  const agent = entry.role === "agent";
  const answers = Object.entries(entry.answers ?? {})
    .map(([, value]) => (Array.isArray(value) ? value.join("、") : String(value)))
    .filter(Boolean);
  const body = agent ? (entry.text ?? "") : [...answers, entry.text].filter(Boolean).join(" ／ ");
  return (
    <div className={`flex gap-2.5 ${agent ? "" : "flex-row-reverse"}`}>
      <div
        className={`grid h-7 w-7 shrink-0 place-items-center rounded-lg ${agent ? "bg-violet-400/15 text-violet-200" : "bg-cyan-400/15 text-cyan-200"}`}
      >
        {agent ? <Bot size={15} /> : <User size={15} />}
      </div>
      <div className={`max-w-[88%] ${agent ? "" : "text-right"}`}>
        <div
          className={`inline-block rounded-2xl px-4 py-2.5 text-left text-[14px] leading-[1.8] ${
            agent ? "bg-white/[0.05] text-slate-100" : "bg-cyan-400/10 whitespace-pre-wrap text-cyan-50"
          }`}
        >
          {agent ? <AgentMessage text={body} /> : body}
          {agent && entry.questions && entry.questions.length > 0 && (
            <ul className="mt-2 space-y-1 text-[13px] text-slate-400">
              {entry.questions.map((question) => (
                <li key={question.id}>・{question.text}</li>
              ))}
            </ul>
          )}
        </div>
        <div className="text-muted-foreground mt-0.5 font-mono text-[11px]">{formatClock(entry.time)}</div>
      </div>
    </div>
  );
}
