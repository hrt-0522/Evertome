import { Bot, Check, ListPlus, Loader2, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useEffect, useRef, useState } from "react";
import { api } from "../../api/client";
import { useChat, useInvalidate, useStore } from "../../api/hooks";
import type { ChatEntry, ChatProposal, ChatState } from "../../api/models";
import { queryKeys } from "../../api/queries";
import { Link } from "@tanstack/react-router";
import { SHELL_LABELS, revisionsLink } from "../../lib/router";
import { useStoredBoolean } from "../../lib/storage";
import { Composer, QuestionCards, useQuestionAnswers } from "../intake/QuestionForm";
import { AgentMessage } from "../ui/AgentMessage";
import { type PaneWidthRule, ResizeHandle, usePaneWidth } from "../ui/ResizeHandle";
import type { Section } from "../../lib/router";

const OPEN_KEY = "evertome.chat.open";
const CHAT_WIDTH: PaneWidthRule = {
  storageKey: "evertome.chat.width",
  defaultWidth: 380,
  minWidth: 300,
  maxWidth: 900,
  maxScreenFraction: 0.6,
};
/** ページからチャットの入力欄に文を入れるときに投げる。閉じていれば欄を開く。 */
export const CHAT_INSERT = "evertome:chat-insert";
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
  "inline-flex items-center gap-1.5 rounded-lg bg-primary/90 px-3 py-1.5 text-[12.5px] font-semibold text-primary-foreground hover:bg-primary disabled:opacity-40";

export function useChatOpen() {
  return useStoredBoolean(OPEN_KEY, false);
}

export function useChatWidth() {
  return usePaneWidth(CHAT_WIDTH);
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
  const { t } = useTranslation();
  // 広い画面では本文の横に並べ、狭い画面（1024px 未満）では本文の上に重ねる
  return (
    <aside
      aria-label={SHELL_LABELS.chat}
      style={{ width: `min(${width}px, 100vw)` }}
      className="border-border bg-popover lg:bg-inset fixed inset-y-0 right-0 z-40 flex shrink-0 flex-col border-l shadow-2xl backdrop-blur lg:sticky lg:top-0 lg:z-auto lg:h-screen lg:shadow-none"
    >
      <ResizeHandle rule={CHAT_WIDTH} width={width} onResize={onResize} side="left" label={t("chat.resize")} />
      <header className="border-border flex items-center justify-between border-b px-4 py-3">
        <div>
          <div className="text-foreground flex items-center gap-2 text-[13px] font-semibold">
            <Bot size={15} /> {SHELL_LABELS.chat}
          </div>
          <div className="text-muted-foreground text-[11px]">
            {section === "revise" ? t("chat.roleRevise") : t("chat.roleDefault")}
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          title={t("common.close")}
          aria-label={t("common.close")}
          className="text-muted-foreground hover:bg-muted rounded-lg p-1.5"
        >
          <X size={16} />
        </button>
      </header>
      {bookId ? (
        <ChatBody key={bookId} bookId={bookId} section={section} />
      ) : (
        <div className="text-muted-foreground p-4 text-[13px]">{t("chat.noBook")}</div>
      )}
    </aside>
  );
}

function ChatBody({ bookId, section }: { bookId: string; section: Section }) {
  // 会話・考えている様子・仕事が変わったら、知らせで読み直す（queries.ts）
  const { t } = useTranslation();
  const chat = useChat(bookId);
  const state = chat.data;
  const store = useStore();
  const invalidate = useInvalidate();
  const setState = (value: ChatState) => store(queryKeys.chat(bookId), value);
  const [actionError, setError] = useState<string | null>(null);
  const error = actionError ?? chat.error;
  const [sending, setSending] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  const busy = state?.busy ?? false;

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
          <div className="bg-muted text-muted-foreground ring-border rounded-xl p-3 text-[13.5px] leading-relaxed ring-1">
            {t("chat.intro")}
            {section === "revise" ? t("chat.introRevise") : t("chat.introDefault")}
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
                () => invalidate(queryKeys.revisions(bookId)), // 案を修正項目にしたら、修正の一覧を読み直す
              )
            }
          />
        ))}
        {busy && (
          <div className="text-muted-foreground flex items-start gap-2 text-[13px]">
            <Loader2 size={14} className="mt-0.5 animate-spin" />
            <div>
              {t("chat.thinking")}
              {state?.activity?.steps.slice(-3).map((step, index) => (
                <div key={index} className="text-muted-foreground truncate text-[12px]">
                  {step.what}
                </div>
              ))}
            </div>
          </div>
        )}
        {!busy && state && <QuestionCards form={form} disabled={disabled} />}
        {(error || state?.error) && (
          <div className="bg-destructive/10 text-destructive rounded-xl px-3 py-2 text-[13.5px]">
            {error ?? state?.error}
          </div>
        )}
        <div ref={bottom} />
      </div>
      <div className="border-border border-t p-3">
        <Composer
          form={form}
          disabled={disabled || !state}
          submitLabel={t("chat.send")}
          placeholder={section === "revise" ? t("chat.placeholderRevise") : t("chat.placeholderDefault")}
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
  const { t } = useTranslation();
  if (entry.role === "system") {
    return <div className="text-muted-foreground text-center text-[12.5px]">{entry.text}</div>;
  }
  if (entry.role === "user") {
    const answers = Object.values(entry.answers ?? {})
      .flat()
      .map(String);
    return (
      <div className="bg-primary/10 text-primary ring-primary/20 ml-8 rounded-xl px-3.5 py-2.5 text-[14px] leading-[1.8] whitespace-pre-wrap ring-1">
        {[...answers, entry.text].filter(Boolean).join("\n")}
      </div>
    );
  }
  return (
    <div className="space-y-2">
      <div className="bg-muted text-foreground ring-border mr-2 rounded-xl px-3.5 py-2.5 text-[14px] leading-[1.8] ring-1">
        <AgentMessage text={entry.text ?? ""} />
      </div>
      {entry.proposals?.map((proposal) => {
        const itemId = accepted[proposal.id];
        const kind = proposal.kind ?? "fix";
        const label = { title: t(`chat.proposal.${kind}.title`), button: t(`chat.proposal.${kind}.button`) };
        const onItem = kind === "retry" || kind === "decline";
        return (
          <div
            key={proposal.id}
            data-proposal={proposal.id}
            className="bg-function/[0.07] ring-function/25 mr-2 rounded-xl p-3 text-[13.5px] leading-relaxed ring-1"
          >
            <div className="text-function mb-1 text-[12px] font-medium">
              {t("chat.proposalHeading", {
                title: label.title,
                targets: [...(onItem ? [proposal.item_id] : []), ...proposal.pages].join(t("chat.listSeparator")),
              })}
            </div>
            {proposal.location && (
              <div className="text-muted-foreground">
                {t("chat.location")}
                {proposal.location}
              </div>
            )}
            <div className="text-foreground">
              {onItem && <span className="text-muted-foreground">{t("chat.reason")}</span>}
              {proposal.problem}
            </div>
            {proposal.request && (
              <div className="text-muted-foreground mt-1">
                {t("chat.request")}
                {proposal.request}
              </div>
            )}
            <div className="mt-2">
              {itemId ? (
                <Link {...revisionsLink(bookId)} className="text-success inline-flex items-center gap-1 text-[12px]">
                  <Check size={13} /> {onItem ? t("chat.appliedToItem", { itemId }) : t("chat.madeItem", { itemId })}
                </Link>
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
