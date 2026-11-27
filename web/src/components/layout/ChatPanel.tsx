import { Bot, Check, ListPlus, Loader2, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../api/client";
import type { ChatEntry, ChatProposal, ChatProposalKind, ChatState } from "../../api/types";
import { bookHref } from "../../lib/router";
import { useStoredBoolean, useStoredNumber } from "../../lib/storage";
import { Composer, QuestionCards, useQuestionAnswers } from "../intake/QuestionForm";
import { AgentMessage } from "../ui/AgentMessage";
import type { Section } from "./AppShell";

const OPEN_KEY = "textbook-creator.chat.open";
const WIDTH_KEY = "textbook-creator.chat.width";
const DEFAULT_WIDTH = 380;
const MIN_WIDTH = 300;
const MAX_WIDTH = 900;
/** 案を修正項目にしたときに投げる。開いている「修正」のページが一覧を読み直す。 */
export const REVISIONS_CHANGED = "textbook-creator:revisions-changed";
/** ページからチャットの入力欄に文を入れるときに投げる。閉じていれば欄を開く。 */
export const CHAT_INSERT = "textbook-creator:chat-insert";
// 欄が閉じていると受け手がいないので、開いて入力欄ができるまで預かっておく
let pendingInsert: string | null = null;

/** チャットの入力欄に文を入れる（送るのはあなた）。修正のページの「チャットで相談する」が使う。 */
export function insertIntoChat(text: string) {
  pendingInsert = text;
  window.dispatchEvent(new Event(CHAT_INSERT));
}

function takePendingInsert(): string | null {
  const text = pendingInsert;
  pendingInsert = null;
  return text;
}
const PRIMARY =
  "inline-flex items-center gap-1.5 rounded-lg bg-cyan-400/90 px-3 py-1.5 text-[12.5px] font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-40";

// 案の種類ごとの札とボタン
const PROPOSAL_LABEL: Record<ChatProposalKind, { title: string; button: string }> = {
  fix: { title: "修正項目の案", button: "修正項目にする" },
  rewrite: { title: "章を書き直す案", button: "章の書き直しにする" },
  retry: { title: "やり直す案", button: "やり直す" },
  decline: { title: "見送る案", button: "見送る" },
};

export function useChatOpen() {
  return useStoredBoolean(OPEN_KEY, false);
}

export function useChatWidth() {
  return useStoredNumber(WIDTH_KEY, DEFAULT_WIDTH);
}

/** 欄の幅の上限。画面が狭いときは、画面の 60% まで。 */
function clampWidth(width: number): number {
  const max = Math.max(MIN_WIDTH, Math.min(MAX_WIDTH, window.innerWidth * 0.6));
  return Math.min(Math.max(width, MIN_WIDTH), max);
}

/** 欄の左の縁。つかんで左右に動かすと幅が変わる。ダブルクリックで元の幅に戻す。 */
function ResizeHandle({ width, onResize }: { width: number; onResize: (width: number) => void }) {
  const start = useRef<{ x: number; width: number } | null>(null);
  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label="チャット欄の幅を変える"
      title="ドラッグで幅を変える（ダブルクリックで元に戻す）"
      onPointerDown={(event) => {
        start.current = { x: event.clientX, width };
        event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={(event) => {
        if (!start.current) return;
        onResize(clampWidth(start.current.width + start.current.x - event.clientX));
      }}
      onPointerUp={(event) => {
        start.current = null;
        event.currentTarget.releasePointerCapture(event.pointerId);
      }}
      onDoubleClick={() => onResize(DEFAULT_WIDTH)}
      className="absolute inset-y-0 -left-1 z-10 w-2 cursor-col-resize hover:bg-cyan-400/30 active:bg-cyan-400/50"
    />
  );
}

/** 右のチャット欄：使い方の説明役。「修正」のページでは修正の聞き取り役も兼ね、修正項目の案を出す。
 *  会話は本ごとに残る。エージェントは読むだけで、原稿も修正項目も書き換えない。 */
export function ChatPanel({
  bookId,
  section,
  width,
  onResize,
  onClose,
}: {
  bookId?: string;
  section: Section;
  width: number;
  onResize: (width: number) => void;
  onClose: () => void;
}) {
  // 広い画面では本文の横に並べ、狭い画面（1024px 未満）では本文の上に重ねる
  return (
    <aside
      style={{ width: `min(${width}px, 100vw)` }}
      className="fixed inset-y-0 right-0 z-40 flex shrink-0 flex-col border-l border-white/5 bg-slate-950/95 shadow-2xl backdrop-blur lg:sticky lg:top-0 lg:z-auto lg:h-screen lg:bg-black/20 lg:shadow-none"
    >
      <ResizeHandle width={width} onResize={onResize} />
      <header className="flex items-center justify-between border-b border-white/5 px-4 py-3">
        <div>
          <div className="flex items-center gap-2 text-[13px] font-semibold text-slate-100">
            <Bot size={15} /> チャット
          </div>
          <div className="text-[11px] text-slate-500">
            {section === "revise" ? "使い方の説明と、修正の聞き取り" : "使い方の説明"}
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          title="閉じる"
          className="rounded-lg p-1.5 text-slate-400 hover:bg-white/5"
        >
          <X size={16} />
        </button>
      </header>
      {bookId ? (
        <ChatBody key={bookId} bookId={bookId} section={section} />
      ) : (
        <div className="p-4 text-[13px] text-slate-400">本を開くと使えます。会話は本ごとに残ります。</div>
      )}
    </aside>
  );
}

function ChatBody({ bookId, section }: { bookId: string; section: Section }) {
  const [state, setState] = useState<ChatState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  const load = useCallback(() => {
    api
      .chat(bookId)
      .then((value) => {
        setState(value);
        setError(null);
      })
      .catch((caught) => setError(String(caught)));
  }, [bookId]);

  useEffect(() => {
    load();
  }, [load]);

  // 考えている間だけ読み直す
  const busy = state?.busy ?? false;
  useEffect(() => {
    if (!busy) return;
    const timer = window.setInterval(load, 1000);
    return () => window.clearInterval(timer);
  }, [busy, load]);

  const count = state?.conversation.length ?? 0;
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [count, busy]);

  const form = useQuestionAnswers(state?.pending_questions ?? []);
  const { setText } = form;
  // 「チャットで相談する」で預けた文を入力欄に足す（書きかけの文は消さない）
  useEffect(() => {
    const take = () => {
      const text = takePendingInsert();
      if (text) setText((previous) => (previous.trim() ? `${previous.trimEnd()}\n\n${text}` : text));
    };
    take();
    window.addEventListener(CHAT_INSERT, take);
    return () => window.removeEventListener(CHAT_INSERT, take);
  }, [setText]);

  const run = async (operation: () => Promise<ChatState>, done?: () => void) => {
    setSending(true);
    try {
      setState(await operation());
      setError(null);
      done?.();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setSending(false);
    }
  };

  const disabled = sending || busy;
  return (
    <>
      <div className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
        {state && state.conversation.length === 0 && (
          <div className="rounded-xl bg-white/[0.03] p-3 text-[13.5px] leading-relaxed text-slate-400 ring-1 ring-white/5">
            Textbook Creator の使い方や、この本の状態を聞けます。
            {section === "revise"
              ? " 直したいところを書くと、修正項目の案にします。要確認の項目は、やり直す・章を書き直す・見送るの案にします。案はボタンを押すまで何も変えません。"
              : " 本を直したいときは、「修正」のページで話しかけてください。"}
          </div>
        )}
        {state?.conversation.map((entry, index) => (
          <Entry
            key={`${entry.time}-${index}`}
            entry={entry}
            accepted={state.accepted}
            bookId={bookId}
            disabled={disabled}
            onAccept={(proposal) =>
              run(
                () => api.acceptChatProposal(bookId, proposal.id),
                () => window.dispatchEvent(new Event(REVISIONS_CHANGED)),
              )
            }
          />
        ))}
        {busy && (
          <div className="flex items-start gap-2 text-[13px] text-slate-400">
            <Loader2 size={14} className="mt-0.5 animate-spin" />
            <div>
              考えています…
              {state?.activity?.steps.slice(-3).map((step, index) => (
                <div key={index} className="truncate text-[12px] text-slate-500">
                  {step.what}
                </div>
              ))}
            </div>
          </div>
        )}
        {!busy && state && <QuestionCards form={form} disabled={disabled} />}
        {(error || state?.error) && (
          <div className="rounded-xl bg-rose-500/10 px-3 py-2 text-[13.5px] text-rose-200">{error ?? state?.error}</div>
        )}
        <div ref={bottom} />
      </div>
      <div className="border-t border-white/5 p-3">
        <Composer
          form={form}
          disabled={disabled || !state}
          submitLabel="送る"
          placeholder={
            section === "revise"
              ? "直したいところや、聞きたいこと（⌘ + Enter で送る）"
              : "聞きたいこと（⌘ + Enter で送る）"
          }
          onSubmit={(answers, text) =>
            run(
              () => api.sendChat(bookId, { text, answers, page: section }),
              () => form.setText(""),
            )
          }
        />
      </div>
    </>
  );
}

function Entry({
  entry,
  accepted,
  bookId,
  disabled,
  onAccept,
}: {
  entry: ChatEntry;
  accepted: Record<string, string>;
  bookId: string;
  disabled: boolean;
  onAccept: (proposal: ChatProposal) => void;
}) {
  if (entry.role === "system") {
    return <div className="text-center text-[12.5px] text-slate-500">{entry.text}</div>;
  }
  if (entry.role === "user") {
    const answers = Object.values(entry.answers ?? {})
      .flat()
      .map(String);
    return (
      <div className="ml-8 rounded-xl bg-cyan-400/10 px-3.5 py-2.5 text-[14px] leading-[1.8] whitespace-pre-wrap text-cyan-50 ring-1 ring-cyan-400/20">
        {[...answers, entry.text].filter(Boolean).join("\n")}
      </div>
    );
  }
  return (
    <div className="space-y-2">
      <div className="mr-2 rounded-xl bg-white/[0.04] px-3.5 py-2.5 text-[14px] leading-[1.8] text-slate-200 ring-1 ring-white/5">
        <AgentMessage text={entry.text ?? ""} />
      </div>
      {entry.proposals?.map((proposal) => {
        const itemId = accepted[proposal.id];
        const kind = proposal.kind ?? "fix";
        const label = PROPOSAL_LABEL[kind];
        const onItem = kind === "retry" || kind === "decline";
        return (
          <div
            key={proposal.id}
            data-proposal={proposal.id}
            className="mr-2 rounded-xl bg-violet-400/[0.07] p-3 text-[13.5px] leading-relaxed ring-1 ring-violet-400/25"
          >
            <div className="mb-1 text-[12px] font-medium text-violet-300">
              {label.title}（{onItem ? `${proposal.item_id}、` : ""}
              {proposal.pages.join("、")}）
            </div>
            {proposal.location && <div className="text-slate-400">場所：{proposal.location}</div>}
            <div className="text-slate-100">
              {onItem && <span className="text-slate-400">理由：</span>}
              {proposal.problem}
            </div>
            {proposal.request && <div className="mt-1 text-slate-400">直し方：{proposal.request}</div>}
            <div className="mt-2">
              {itemId ? (
                <a
                  href={bookHref(bookId, "revise")}
                  className="inline-flex items-center gap-1 text-[12px] text-lime-300"
                >
                  <Check size={13} /> {onItem ? `${itemId} に反映しました` : `修正項目 ${itemId} にしました`}
                </a>
              ) : (
                <button type="button" className={PRIMARY} disabled={disabled} onClick={() => onAccept(proposal)}>
                  <ListPlus size={13} /> {label.button}
                </button>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
