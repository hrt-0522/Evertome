import { RefreshCw } from "lucide-react";
import { useMemo, useState } from "react";
import { useLinks } from "../api/hooks";
import type { LinkOutcome, LinkSummary } from "../api/models";
import { Pill } from "../components/ui/StatusBadge";
import { DataTable, dataColumns } from "../components/ui/DataTable";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDateTime } from "../lib/format";
import { SECTION_LABELS } from "../lib/router";

const FIELD =
  "rounded-lg bg-black/30 px-3 py-1.5 text-[13px] text-slate-100 ring-1 ring-white/10 placeholder:text-slate-600 focus:ring-cyan-400/50 focus:outline-none";
const BUTTON =
  "rounded-lg px-3 py-1.5 text-[12.5px] font-medium ring-1 ring-white/10 text-slate-200 hover:bg-white/5 disabled:opacity-40";

// 結果の並びと色（domain/link_visits.py の LinkOutcome と同じ）
const OUTCOMES: LinkOutcome[] = ["取れた", "転送", "失敗", "空", "結果なし"];
const OUTCOME_TONE: Record<LinkOutcome, "lime" | "amber" | "rose" | "slate"> = {
  取れた: "lime",
  転送: "amber",
  失敗: "rose",
  空: "amber",
  結果なし: "slate",
};

type Filter = "all" | "problem" | "cited" | "cited_unvisited" | "search";
const FILTERS: { value: Filter; label: string }[] = [
  { value: "all", label: "すべて" },
  { value: "problem", label: "取れなかったものがある" },
  { value: "cited", label: "引用した資料" },
  { value: "cited_unvisited", label: "引用したのに見に行った記録がない" },
  { value: "search", label: "検索語" },
];

function hasProblem(link: LinkSummary): boolean {
  return OUTCOMES.some((outcome) => outcome !== "取れた" && (link.outcomes[outcome] ?? 0) > 0);
}

function passes(link: LinkSummary, filter: Filter, role: string, place: string, query: string): boolean {
  if (filter === "problem" && !hasProblem(link)) return false;
  if (filter === "cited" && !link.cited) return false;
  if (filter === "cited_unvisited" && !(link.cited && link.visits === 0)) return false;
  if (filter === "search" && link.tool !== "WebSearch") return false;
  if (filter !== "search" && filter !== "all" && link.tool !== "WebFetch") return false;
  if (role && !link.roles.includes(role)) return false;
  if (place && !link.places.includes(place) && !(link.cited_in ?? []).includes(place)) return false;
  if (query) {
    const needle = query.toLowerCase();
    if (!`${link.target} ${link.title}`.toLowerCase().includes(needle)) return false;
  }
  return true;
}

/** 参照したリンク（#168）：エージェントが本を作るなかで見に行った URL と検索語、その結果。
 *  Web 上の文書をちゃんと読めているか（取れたか・失敗したか、どの章のどの役か）を確かめる。 */
export function LinksPage({ bookId }: { bookId: string }) {
  const { data: state, error, fetching: loading, reload } = useLinks(bookId);
  const [filter, setFilter] = useState<Filter>("all");
  const [role, setRole] = useState("");
  const [place, setPlace] = useState("");
  const [query, setQuery] = useState("");

  const places = useMemo(
    () => [...new Set((state?.links ?? []).flatMap((link) => [...link.places, ...(link.cited_in ?? [])]))].sort(),
    [state?.links],
  );
  const shown = useMemo(
    () => (state?.links ?? []).filter((link) => passes(link, filter, role, place, query)),
    [state?.links, filter, role, place, query],
  );

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[22px] font-semibold text-slate-50">{SECTION_LABELS.links}</h1>
          <p className="mt-1 text-[13px] text-slate-400">
            エージェントが本を作るなかで実際に見に行った
            URL（WebFetch）と検索語（WebSearch）の一覧です。実行の生ログから プログラムが集め、本のフォルダの
            research/visits.jsonl に残します（バージョンの記録に入ります）。取れたか・失敗したか、
            どの章のどの役が見に行ったかで、Web 上の文書を読めているかを確かめられます。
          </p>
        </div>
        <button type="button" className={BUTTON} onClick={reload} disabled={loading} title="読み直す">
          <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
        </button>
      </div>

      {error && <div className="rounded-xl bg-rose-500/10 px-4 py-2 text-[13px] text-rose-200">{error}</div>}
      {!state && !error && (
        <div className="text-muted-foreground text-[13px]">
          読み込み中…（初めて開くときは生ログを読むので時間がかかります）
        </div>
      )}

      {state && (
        <div
          className="glass flex flex-wrap gap-x-6 gap-y-2 rounded-2xl px-4 py-3 text-[13px] text-slate-300"
          data-links-totals
        >
          <span>
            見に行った回数 <b className="font-mono text-slate-100">{state.totals.fetches}</b>（URL{" "}
            <b className="font-mono text-slate-100">{state.totals.urls}</b> 種類）
          </span>
          <span>
            検索 <b className="font-mono text-slate-100">{state.totals.searches}</b> 回
          </span>
          <span className="flex flex-wrap items-center gap-1.5">
            {OUTCOMES.filter((outcome) => state.totals.outcomes[outcome] > 0).map((outcome) => (
              <Pill key={outcome} tone={OUTCOME_TONE[outcome]}>
                {outcome} {state.totals.outcomes[outcome]}
              </Pill>
            ))}
          </span>
          <span>
            引用した資料 <b className="font-mono text-slate-100">{state.totals.cited}</b>（うち見に行った記録がない{" "}
            <b className="font-mono text-slate-100">{state.totals.cited_unvisited}</b>）
          </span>
        </div>
      )}

      {state && (
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="結果で絞る"
            className={FIELD}
            value={filter}
            onChange={(event) => setFilter(event.target.value as Filter)}
          >
            {FILTERS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
          <select
            aria-label="役で絞る"
            className={FIELD}
            value={role}
            onChange={(event) => setRole(event.target.value)}
          >
            <option value="">すべての役</option>
            {Object.entries(state.roles).map(([name, count]) => (
              <option key={name} value={name}>
                {name}（{count}）
              </option>
            ))}
          </select>
          <select
            aria-label="章で絞る"
            className={FIELD}
            value={place}
            onChange={(event) => setPlace(event.target.value)}
          >
            <option value="">すべての章</option>
            {places.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
          <input
            className={`${FIELD} min-w-56 flex-1`}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            aria-label="URL・題で探す"
            placeholder="URL・題で探す"
          />
          <span className="text-muted-foreground text-[12px]">{shown.length} 件</span>
        </div>
      )}

      {state && shown.length === 0 && (
        <EmptyState title={state.links.length ? "合うリンクはありません" : "見に行ったリンクはまだありません"}>
          エージェントが WebFetch・WebSearch を使うと、ここに入ります。
        </EmptyState>
      )}

      {shown.length > 0 && (
        <div className="glass rounded-2xl">
          <DataTable
            label="参照したリンク"
            data={shown}
            columns={LINK_COLUMNS}
            getRowId={(link) => `${link.tool} ${link.target}`}
            rowData={(link) => ({ "data-link-target": link.target })}
          />
        </div>
      )}
    </div>
  );
}

const column = dataColumns<LinkSummary>();

/** 参照したリンクの列（#371）。見出しを押すと並べ替える */
const LINK_COLUMNS = [
  column.accessor("target", {
    header: "URL・検索語",
    meta: { className: "max-w-[28rem] align-top whitespace-normal" },
    cell: ({ row: { original: link } }) => <LinkTarget link={link} />,
  }),
  column.accessor("visits", {
    header: "回数",
    meta: { align: "right", className: "align-top font-mono text-slate-200 tabular-nums" },
  }),
  column.accessor("last_outcome", {
    header: "結果",
    meta: { className: "align-top whitespace-normal" },
    cell: ({ row: { original: link } }) => <LinkOutcomes link={link} />,
  }),
  column.accessor((link) => link.places.join(" "), {
    id: "places",
    header: "章",
    meta: { className: "align-top font-mono text-[11.5px] text-slate-300" },
  }),
  column.accessor((link) => link.roles.join("・"), {
    id: "roles",
    header: "役",
    meta: { className: "align-top text-[11.5px] text-slate-300" },
  }),
  column.accessor("last_at", {
    header: "最後に見た",
    sortFn: "datetime",
    meta: { className: "align-top text-[11.5px] text-slate-400" },
    cell: (info) => (info.getValue() ? formatDateTime(info.getValue()) : "―"),
  }),
];

function LinkTarget({ link }: { link: LinkSummary }) {
  return (
    <>
      {link.tool === "WebFetch" ? (
        <a className="break-all text-cyan-300 hover:underline" href={link.target} target="_blank" rel="noreferrer">
          {link.target}
        </a>
      ) : (
        <span className="text-slate-200">
          <Pill tone="violet">検索</Pill> {link.target}
        </span>
      )}
      {link.cited && (
        <div className="mt-1 text-[11.5px] text-slate-400">
          <Pill tone="cyan">引用</Pill> {link.title}（{(link.cited_in ?? []).join("・")}、確認日 {link.checked_on}）
        </div>
      )}
      {link.last_detail && link.last_outcome !== "取れた" && (
        <div className="mt-1 text-[11.5px] break-all text-rose-200/80">{link.last_detail}</div>
      )}
    </>
  );
}

function LinkOutcomes({ link }: { link: LinkSummary }) {
  return (
    <>
      <div className="flex flex-wrap gap-1">
        {OUTCOMES.filter((outcome) => (link.outcomes[outcome] ?? 0) > 0).map((outcome) => (
          <Pill key={outcome} tone={OUTCOME_TONE[outcome]}>
            {outcome} {link.outcomes[outcome]}
          </Pill>
        ))}
        {link.visits === 0 && <Pill tone="amber">見に行った記録なし</Pill>}
      </div>
      {link.last_status !== null && (
        <div className="text-muted-foreground mt-1 font-mono text-[11px]">最後 HTTP {link.last_status}</div>
      )}
    </>
  );
}
