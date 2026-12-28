import {
  historyEventName,
  historyNoteText,
  revisionPageName,
  revisionSourceName,
  revisionStatusName,
} from "../i18n/vocab";
import { useTranslation } from "react-i18next";
import { i18n } from "../i18n";
import { ListPlus, MessageSquare, RefreshCw, ScanSearch } from "lucide-react";
import { useCallback, useMemo, useState } from "react";
import { api, type NewRevision, type RevisionsState } from "../api/client";
import { useAwaitJob, useRevisions, useStore } from "../api/hooks";
import type { BookSummary, HumanRevisionStatus, RevisionItem, RevisionKind, RevisionStatus } from "../api/models";
import { queryKeys } from "../api/queries";
import { insertIntoChat } from "../components/layout/ChatPanel";
import { Pill } from "../components/ui/StatusBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDateTime } from "../lib/format";
import { SECTION_LABELS } from "../lib/router";

const STATUS_ORDER: RevisionStatus[] = ["candidate", "accepted", "fixing", "needs_human", "fixed", "declined"];
const STATUS_TONE: Record<RevisionStatus, "slate" | "cyan" | "lime" | "amber" | "rose" | "violet"> = {
  candidate: "violet",
  accepted: "cyan",
  fixing: "cyan",
  fixed: "lime",
  needs_human: "amber",
  declined: "slate",
};
// 人が押す操作（移る先の状態ごと）
type ActionStatus = "accepted" | "declined" | "candidate";
const ACTIONS = new Set<RevisionStatus>(["accepted", "declined", "candidate"]);

type Filter = RevisionStatus | "yours" | "all";
const FILTERS: Filter[] = ["yours", ...STATUS_ORDER, "all"];

function filterLabel(filter: Filter): string {
  if (filter === "yours") return i18n.t("revise.yours");
  if (filter === "all") return i18n.t("revise.all");
  return i18n.t(`revise.status.${filter}`);
}
// 振り分け役がまだ見ていない候補（読者と仕上げから届いたもの）。直すループが先に振り分ける
const JUDGED_SOURCES = ["feedback", "finish"];
function waitingForJudge(item: RevisionItem): boolean {
  // 2026-11-18 より前に「あなたに決めてほしい」で残った候補も、次の振り分けで決め直す（#52）
  return item.status === "candidate" && JUDGED_SOURCES.includes(item.source) && (!item.judged || item.ask !== "");
}
/** あなたが決めること：あなたが候補に戻した項目と、直すループで直らなかった項目。
 *  採用・直し中はループの仕事なので入れない。 */
function isYours(item: RevisionItem): boolean {
  if (item.waiting) return false; // 章が直れば、自分で採用に戻る
  return item.status === "needs_human" || (item.status === "candidate" && !waitingForJudge(item));
}

/** ループの仕事の件数（1 行で見せる）。並びは、ループが進める順。 */
function progressOf(items: RevisionItem[]): { label: string; count: number }[] {
  const count = (test: (item: RevisionItem) => boolean) => items.filter(test).length;
  return [
    { label: i18n.t("revise.progress.judge"), count: count(waitingForJudge) },
    { label: i18n.t("revise.progress.accepted"), count: count((item) => item.status === "accepted") },
    { label: i18n.t("revise.progress.fixing"), count: count((item) => item.status === "fixing") },
    { label: i18n.t("revise.progress.fixed"), count: count((item) => item.status === "fixed") },
    { label: i18n.t("revise.progress.declined"), count: count((item) => item.status === "declined") },
  ];
}

/** 「チャットで相談する」で入力欄に入れる文。チャットの役が本のフォルダで項目を読み直せるよう、ID を入れる。 */
function chatPromptFor(item: RevisionItem, labels: Record<string, string>): string {
  const last = item.history.at(-1);
  const lines = [
    i18n.t("revise.chat.head", {
      id: item.id,
      status: revisionStatusName(item.status),
      rewrite: item.kind === "rewrite" ? i18n.t("revise.chat.rewrite") : "",
    }),
    i18n.t("revise.chat.pages", {
      pages: item.pages.map((page) => labels[page] ?? page).join(i18n.t("revise.pageSeparator")),
      location: item.location ? i18n.t("revise.chat.location", { location: item.location }) : "",
    }),
    i18n.t("revise.chat.problem", { problem: item.problem }),
    i18n.t("revise.chat.request", { request: item.request || i18n.t("revise.chat.noRequest") }),
  ];
  if (last) {
    lines.push(
      i18n.t("revise.chat.last", {
        event: historyEventName(last),
        note: last.note ? i18n.t("revise.chat.note", { note: historyNoteText(last) }) : "",
      }),
    );
  }
  lines.push(item.status === "needs_human" ? i18n.t("revise.chat.askNeedsHuman") : i18n.t("revise.chat.ask"));
  return lines.join("\n");
}

const FIELD =
  "w-full rounded-lg bg-inset px-3 py-2 text-[13px] text-foreground ring-1 ring-border placeholder:text-muted-foreground focus:ring-primary/50 focus:outline-none";
const BUTTON =
  "rounded-lg px-3 py-1.5 text-[12.5px] font-medium ring-1 ring-border text-foreground hover:bg-muted disabled:opacity-40";
const PRIMARY =
  "rounded-lg bg-primary/90 px-3.5 py-1.5 text-[13px] font-semibold text-primary-foreground hover:bg-primary disabled:opacity-40";

/** 修正：修正項目の一覧。候補を採用・見送り、手で足す、機械の検査から取り込む。
 *  採用した項目は、直すループ（グラフ revise）が 1 件ずつ直す。自動で直すがオンなら、
 *  画面のサーバーの見回りが、何も動いていないときに直すループを起こす。 */
export function RevisePage({ summary, reload }: { summary: BookSummary; reload: () => void }) {
  const { t } = useTranslation();
  const bookId = summary.book.id;
  const { data: state, error: loadError, reload: load } = useRevisions(bookId);
  const store = useStore();
  const [actionError, setError] = useState<string | null>(null);
  const error = actionError ?? loadError;
  const [notice, setNotice] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  // 最初はあなたが見るものだけ。今までの一覧は、振り分けを確かめる・候補に戻すときに開く
  const [showAll, setShowAll] = useState(false);
  const [busy, setBusy] = useState(false);

  /** 操作を送り、返ってきた一覧に置き換える（失敗したら理由を出す）。 */
  const run = useCallback(
    async (operation: () => Promise<RevisionsState>, done?: (value: RevisionsState) => void) => {
      setBusy(true);
      try {
        const value = await operation();
        store(queryKeys.revisions(bookId), {
          items: value.items,
          counts: value.counts,
          pages: value.pages,
          auto_revise: value.auto_revise,
        });
        setError(null);
        done?.(value);
        reload();
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
      } finally {
        setBusy(false);
      }
    },
    [reload, store, bookId],
  );
  const awaitJob = useAwaitJob();
  // 機械の検査は全章を読むので仕事（202）。終わるまで待ち、足した数（仕事の summary）を出す（#269）
  const importChecks = async () => {
    let summary: string | null = null;
    await run(
      async () => {
        summary = (await awaitJob(await api.importCheckRevisions(bookId))).summary;
        return api.revisions(bookId);
      },
      () => setNotice(summary),
    );
  };

  const labels = useMemo(
    () => Object.fromEntries((state?.pages ?? []).map((page) => [page.id, revisionPageName(page)])),
    [state?.pages],
  );
  const shown = useMemo(() => {
    const items = [...(state?.items ?? [])].reverse(); // 新しい順
    if (!showAll) return items.filter(isYours);
    if (filter === "all") return items;
    if (filter === "yours") return items.filter(isYours);
    return items.filter((item) => item.status === filter);
  }, [state?.items, filter, showAll]);

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-foreground text-[22px] font-semibold">{SECTION_LABELS.revise}</h1>
          <p className="text-muted-foreground mt-1 text-[13px]">{t("revise.about")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {state && (
            <label className="text-foreground flex cursor-pointer items-center gap-2 text-[12.5px]">
              <input
                type="checkbox"
                checked={state.auto_revise}
                disabled={busy}
                onChange={(event) =>
                  run(async () => {
                    await api.updateSettings(bookId, { auto_revise: event.target.checked });
                    return api.revisions(bookId);
                  })
                }
                className="accent-primary"
              />
              {t("revise.autoRevise")}
            </label>
          )}
          <button type="button" className={BUTTON} disabled={busy} onClick={() => void importChecks()}>
            <span className="inline-flex items-center gap-1.5">
              <ScanSearch size={14} /> {t("revise.importChecks")}
            </span>
          </button>
          <button type="button" className={BUTTON} onClick={load} title={t("revise.reload")}>
            <RefreshCw size={14} />
          </button>
        </div>
      </div>

      {error && <div className="bg-destructive/10 text-destructive rounded-xl px-4 py-2 text-[13px]">{error}</div>}
      {notice && <div className="bg-primary/10 text-primary rounded-xl px-4 py-2 text-[13px]">{notice}</div>}

      {state && (
        <AddForm
          pages={state.pages}
          busy={busy}
          onSubmit={(body, clear) => run(() => api.addRevision(bookId, body), clear)}
        />
      )}

      {state && (
        <div
          data-revise-progress
          className="bg-muted text-muted-foreground ring-border flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl px-4 py-2 text-[12.5px] ring-1"
        >
          <span className="text-muted-foreground">{t("revise.loopWork")}</span>
          {progressOf(state.items).map((part) => (
            <span key={part.label}>
              {part.label} {part.count}
            </span>
          ))}
          <button
            type="button"
            aria-pressed={showAll}
            onClick={() => setShowAll((value) => !value)}
            className="text-primary ml-auto text-[12px] hover:underline"
          >
            {showAll ? t("revise.onlyYours") : t("revise.showAll")}
          </button>
        </div>
      )}

      {showAll && (
        <div className="flex flex-wrap gap-1.5">
          {FILTERS.map((option) => {
            const count =
              option === "all"
                ? state?.items.length
                : option === "yours"
                  ? state?.items.filter(isYours).length
                  : state?.counts[option];
            return (
              <button
                key={option}
                type="button"
                onClick={() => setFilter(option)}
                className={`rounded-full px-3 py-1 text-[12px] ring-1 ${
                  filter === option ? "bg-primary/15 text-primary ring-primary/40" : "text-muted-foreground ring-border"
                }`}
              >
                {filterLabel(option)} {count ?? 0}
              </button>
            );
          })}
        </div>
      )}

      {!state && !error && <div className="text-muted-foreground text-[13px]">{t("common.loading")}</div>}
      {state && shown.length === 0 && (
        <EmptyState title={showAll ? t("revise.emptyAll") : t("revise.emptyYours")}>
          {showAll ? t("revise.emptyAllHint") : t("revise.emptyYoursHint")}
        </EmptyState>
      )}
      <div className="space-y-3">
        {shown.map((item) => (
          <ItemCard
            key={item.id}
            item={item}
            labels={labels}
            busy={busy}
            onStatus={(status) => run(() => api.setRevisionStatus(bookId, item, status))}
            onEditRequest={(request) => run(() => api.editRevision(bookId, item, { request }))}
            onAsk={() => insertIntoChat(chatPromptFor(item, labels))}
          />
        ))}
      </div>
    </div>
  );
}

function AddForm({
  pages,
  busy,
  onSubmit,
}: {
  pages: RevisionsState["pages"];
  busy: boolean;
  onSubmit: (body: NewRevision, clear: () => void) => void;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  // 直す：指摘のところを直す役が直す。章を書き直す：章を 1 つ、執筆役が書き直す（#41）
  const [kind, setKind] = useState<RevisionKind>("fix");
  const [selected, setSelected] = useState<string[]>([]);
  const [location, setLocation] = useState("");
  const [problem, setProblem] = useState("");
  const [request, setRequest] = useState("");
  const rewrite = kind === "rewrite";
  // 書き直せるのは章と表紙の本文（#80）。付録は選べない
  const choices = rewrite ? pages.filter((page) => /^ch\d+$/.test(page.id) || page.id === "index") : pages;
  const clear = () => {
    setKind("fix");
    setSelected([]);
    setLocation("");
    setProblem("");
    setRequest("");
    setOpen(false);
  };
  const ready = selected.length > 0 && problem.trim().length > 0;

  if (!open) {
    return (
      <button type="button" className={BUTTON} onClick={() => setOpen(true)}>
        <span className="inline-flex items-center gap-1.5">
          <ListPlus size={14} /> {t("revise.add")}
        </span>
      </button>
    );
  }
  return (
    <Panel title={t("revise.addTitle")}>
      <form
        className="space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (ready && !busy)
            onSubmit({ kind, pages: selected, location: rewrite ? "" : location, problem, request }, clear);
        }}
      >
        <div className="flex gap-1.5">
          {(["fix", "rewrite"] as const).map((value) => (
            <button
              key={value}
              type="button"
              aria-pressed={kind === value}
              onClick={() => {
                setKind(value);
                setSelected([]);
              }}
              className={`rounded-md px-2.5 py-1 text-[12px] ring-1 ${
                kind === value ? "bg-primary/15 text-primary ring-primary/40" : "text-muted-foreground ring-border"
              }`}
            >
              {t(`revise.kind.${value}`)}
            </button>
          ))}
        </div>
        {rewrite && <p className="text-muted-foreground text-[12px] leading-relaxed">{t("revise.rewriteAbout")}</p>}
        <div>
          <div className="text-muted-foreground mb-1 text-[12px]">
            {rewrite ? t("revise.rewriteTarget") : t("revise.fixTarget")}
          </div>
          <div className="flex max-h-40 flex-wrap gap-1.5 overflow-y-auto">
            {choices.map((page) => {
              const on = selected.includes(page.id);
              return (
                <button
                  key={page.id}
                  type="button"
                  data-page={page.id}
                  aria-pressed={on}
                  onClick={() =>
                    setSelected((previous) =>
                      rewrite ? [page.id] : on ? previous.filter((id) => id !== page.id) : [...previous, page.id],
                    )
                  }
                  className={`rounded-md px-2 py-1 text-[12px] ring-1 ${
                    on ? "bg-primary/15 text-primary ring-primary/40" : "text-muted-foreground ring-border"
                  }`}
                >
                  {revisionPageName(page)}
                </button>
              );
            })}
          </div>
        </div>
        {!rewrite && (
          <input
            className={FIELD}
            value={location}
            onChange={(event) => setLocation(event.target.value)}
            placeholder={t("revise.location")}
          />
        )}
        <textarea
          className={`${FIELD} min-h-[64px]`}
          value={problem}
          onChange={(event) => setProblem(event.target.value)}
          placeholder={rewrite ? t("revise.rewriteReason") : t("revise.problem")}
        />
        <textarea
          className={`${FIELD} min-h-[48px]`}
          value={request}
          onChange={(event) => setRequest(event.target.value)}
          placeholder={rewrite ? t("revise.rewriteRequest") : t("revise.fixRequest")}
        />
        <div className="flex justify-end gap-2">
          <button type="button" className={BUTTON} onClick={clear}>
            {t("revise.cancel")}
          </button>
          <button type="submit" className={PRIMARY} disabled={!ready || busy}>
            {t("revise.submit")}
          </button>
        </div>
      </form>
    </Panel>
  );
}

function ItemCard({
  item,
  labels,
  busy,
  onStatus,
  onEditRequest,
  onAsk,
}: {
  item: RevisionItem;
  labels: Record<string, string>;
  busy: boolean;
  onStatus: (status: HumanRevisionStatus) => void;
  onEditRequest: (request: string) => void;
  onAsk: () => void;
}) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState(false);
  const [request, setRequest] = useState(item.request);
  const [showHistory, setShowHistory] = useState(false);
  const last = item.history.at(-1);

  return (
    <div data-revision={item.id} className="glass rounded-2xl p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-muted-foreground font-mono text-[12px]">{item.id}</span>
        <Pill tone={STATUS_TONE[item.status]}>{revisionStatusName(item.status)}</Pill>
        <span className="text-muted-foreground text-[12px]">{revisionSourceName(item.source)}</span>
        <span className="text-muted-foreground text-[12px]">{formatDateTime(item.updated_at)}</span>
        {item.kind === "rewrite" && <Pill tone="slate">{t("revise.rewriteTag")}</Pill>}
        {item.waiting && <Pill tone="slate">{t("revise.waitingForChapter")}</Pill>}
        {waitingForJudge(item) && <Pill tone="slate">{t("revise.progress.judge")}</Pill>}
        <div className="ml-auto flex flex-wrap gap-1.5">
          {isYours(item) && (
            <button type="button" className={BUTTON} onClick={onAsk} title={t("revise.askTitle")}>
              <span className="inline-flex items-center gap-1.5">
                <MessageSquare size={14} /> {t("revise.askChat")}
              </span>
            </button>
          )}
          {item.next_statuses.map((status) => (
            <button
              key={status}
              type="button"
              disabled={busy}
              onClick={() => onStatus(status)}
              className={status === "accepted" ? PRIMARY : BUTTON}
            >
              {item.status === "needs_human" && status === "accepted"
                ? t("revise.retry")
                : item.status === "fixed" && status === "accepted"
                  ? t("revise.fixAgain")
                  : ACTIONS.has(status)
                    ? t(`revise.action.${status as ActionStatus}`)
                    : ""}
            </button>
          ))}
        </div>
      </div>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {item.pages.map((page) => (
          <span key={page} className="bg-muted text-foreground rounded-md px-2 py-0.5 text-[12px]">
            {labels[page] ?? page}
          </span>
        ))}
        {item.location && <span className="text-muted-foreground text-[12px]">　{item.location}</span>}
      </div>
      <div className="text-foreground mt-2 text-[13.5px] leading-relaxed whitespace-pre-wrap">
        {item.quoted ? (
          <blockquote className="border-function/50 text-foreground border-l-2 pl-3">
            <div className="text-muted-foreground mb-0.5 text-[11px]">{t("revise.quoted")}</div>
            {item.problem}
          </blockquote>
        ) : (
          item.problem
        )}
      </div>
      {item.ask && item.status === "candidate" && (
        <div className="bg-warning/10 text-warning ring-warning/20 mt-2 rounded-xl px-3 py-2 text-[13px] whitespace-pre-wrap ring-1">
          <div className="text-warning mb-0.5 text-[11.5px] font-semibold">{t("revise.decide")}</div>
          {item.ask}
        </div>
      )}
      <div className="text-foreground mt-2 text-[13px]">
        {editing ? (
          <div className="space-y-2">
            <textarea
              className={`${FIELD} min-h-[48px]`}
              value={request}
              onChange={(event) => setRequest(event.target.value)}
              placeholder={t("revise.request")}
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                className={BUTTON}
                onClick={() => {
                  setRequest(item.request);
                  setEditing(false);
                }}
              >
                {t("revise.cancel")}
              </button>
              <button
                type="button"
                className={PRIMARY}
                disabled={busy}
                onClick={() => {
                  onEditRequest(request);
                  setEditing(false);
                }}
              >
                {t("revise.save")}
              </button>
            </div>
          </div>
        ) : (
          <div className="flex items-start gap-2">
            <span className="text-muted-foreground shrink-0">{t("revise.requestLabel")}</span>
            <span className="flex-1 whitespace-pre-wrap">{item.request || t("revise.noRequest")}</span>
            {item.editable && (
              <button
                type="button"
                className="text-primary text-[12px] hover:underline"
                onClick={() => setEditing(true)}
              >
                {t("revise.editRequest")}
              </button>
            )}
          </div>
        )}
      </div>
      {last && (
        <button
          type="button"
          className="text-muted-foreground hover:text-foreground mt-2 text-[11.5px]"
          onClick={() => setShowHistory((value) => !value)}
        >
          {showHistory
            ? t("revise.closeHistory")
            : t("revise.history", {
                event: historyEventName(last),
                note: last.note ? t("revise.historyNote", { note: historyNoteText(last) }) : "",
              })}
        </button>
      )}
      {showHistory && (
        <ul className="text-muted-foreground mt-1 space-y-0.5 text-[12px]">
          {item.history.map((entry, index) => (
            <li key={index}>
              {t("revise.historyEntry", {
                time: formatDateTime(entry.time),
                event: historyEventName(entry),
                note: entry.note ? t("revise.historyEntryNote", { note: historyNoteText(entry) }) : "",
              })}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
