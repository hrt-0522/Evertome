import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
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
  "rounded-lg bg-inset px-3 py-1.5 text-[13px] text-foreground ring-1 ring-border placeholder:text-muted-foreground focus:ring-primary/50 focus:outline-none";
const BUTTON =
  "rounded-lg px-3 py-1.5 text-[12.5px] font-medium ring-1 ring-border text-foreground hover:bg-muted disabled:opacity-40";

// 結果の並びと色（domain/link_visits.py の LinkOutcome と同じ。値はサーバーの日本語なので、辞書の ID に読み替える）
type OutcomeId = "ok" | "redirect" | "failed" | "empty" | "none";
const OUTCOMES: { value: LinkOutcome; id: OutcomeId; tone: "lime" | "amber" | "rose" | "slate" }[] = [
  { value: "取れた", id: "ok", tone: "lime" }, // i18n-ignore
  { value: "転送", id: "redirect", tone: "amber" }, // i18n-ignore
  { value: "失敗", id: "failed", tone: "rose" }, // i18n-ignore
  { value: "空", id: "empty", tone: "amber" }, // i18n-ignore
  { value: "結果なし", id: "none", tone: "slate" }, // i18n-ignore
];
const FETCHED = OUTCOMES[0].value;

type Filter = "all" | "problem" | "cited" | "cited_unvisited" | "search";
const FILTERS: Filter[] = ["all", "problem", "cited", "cited_unvisited", "search"];

function hasProblem(link: LinkSummary): boolean {
  return OUTCOMES.some(({ value }) => value !== FETCHED && (link.outcomes[value] ?? 0) > 0);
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
  const { t } = useTranslation();
  const { data: state, error, fetching: loading, reload } = useLinks(bookId);
  const [filter, setFilter] = useState<Filter>("all");
  const [role, setRole] = useState("");
  const [place, setPlace] = useState("");
  const [query, setQuery] = useState("");
  const columns = useMemo(() => linkColumns(t), [t]);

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
          <h1 className="text-foreground text-[22px] font-semibold">{SECTION_LABELS.links}</h1>
          <p className="text-muted-foreground mt-1 text-[13px]">{t("links.about")}</p>
        </div>
        <button type="button" className={BUTTON} onClick={reload} disabled={loading} title={t("links.reload")}>
          <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
        </button>
      </div>

      {error && <div className="bg-destructive/10 text-destructive rounded-xl px-4 py-2 text-[13px]">{error}</div>}
      {!state && !error && <div className="text-muted-foreground text-[13px]">{t("links.loading")}</div>}

      {state && (
        <div
          className="glass text-foreground flex flex-wrap gap-x-6 gap-y-2 rounded-2xl px-4 py-3 text-[13px]"
          data-links-totals
        >
          <span>
            {t("links.fetchesLabel")} <b className="text-foreground font-mono">{state.totals.fetches}</b>
            {t("links.urls", { count: state.totals.urls })}
          </span>
          <span>{t("links.searches", { count: state.totals.searches })}</span>
          <span className="flex flex-wrap items-center gap-1.5">
            {OUTCOMES.filter(({ value }) => state.totals.outcomes[value] > 0).map((outcome) => (
              <Pill key={outcome.id} tone={outcome.tone}>
                {t(`links.outcome.${outcome.id}`)} {state.totals.outcomes[outcome.value]}
              </Pill>
            ))}
          </span>
          <span>
            {t("links.cited", { count: state.totals.cited })}
            {t("links.citedUnvisited", { count: state.totals.cited_unvisited })}
          </span>
        </div>
      )}

      {state && (
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label={t("links.filterByResult")}
            className={FIELD}
            value={filter}
            onChange={(event) => setFilter(event.target.value as Filter)}
          >
            {FILTERS.map((option) => (
              <option key={option} value={option}>
                {t(`links.filter.${option}`)}
              </option>
            ))}
          </select>
          <select
            aria-label={t("links.filterByRole")}
            className={FIELD}
            value={role}
            onChange={(event) => setRole(event.target.value)}
          >
            <option value="">{t("links.allRoles")}</option>
            {Object.entries(state.roles).map(([name, count]) => (
              <option key={name} value={name}>
                {t("links.roleCount", { name, count })}
              </option>
            ))}
          </select>
          <select
            aria-label={t("links.filterByChapter")}
            className={FIELD}
            value={place}
            onChange={(event) => setPlace(event.target.value)}
          >
            <option value="">{t("links.allChapters")}</option>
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
            aria-label={t("links.search")}
            placeholder={t("links.search")}
          />
          <span className="text-muted-foreground text-[12px]">{t("links.shown", { count: shown.length })}</span>
        </div>
      )}

      {state && shown.length === 0 && (
        <EmptyState title={state.links.length ? t("links.noMatch") : t("links.empty")}>
          {t("links.emptyHint")}
        </EmptyState>
      )}

      {shown.length > 0 && (
        <div className="glass rounded-2xl">
          <DataTable
            label={t("links.list")}
            data={shown}
            columns={columns}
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
function linkColumns(t: TFunction) {
  return [
    column.accessor("target", {
      header: t("links.column.target"),
      meta: { className: "max-w-[28rem] align-top whitespace-normal" },
      cell: ({ row: { original: link } }) => <LinkTarget link={link} />,
    }),
    column.accessor("visits", {
      header: t("links.column.visits"),
      meta: { align: "right", className: "align-top font-mono text-foreground tabular-nums" },
    }),
    column.accessor("last_outcome", {
      header: t("links.column.result"),
      meta: { className: "align-top whitespace-normal" },
      cell: ({ row: { original: link } }) => <LinkOutcomes link={link} />,
    }),
    column.accessor((link) => link.places.join(" "), {
      id: "places",
      header: t("links.column.chapters"),
      meta: { className: "align-top font-mono text-[11.5px] text-foreground" },
    }),
    column.accessor((link) => link.roles.join(t("links.roleSeparator")), {
      id: "roles",
      header: t("links.column.roles"),
      meta: { className: "align-top text-[11.5px] text-foreground" },
    }),
    column.accessor("last_at", {
      header: t("links.column.last"),
      sortFn: "datetime",
      meta: { className: "align-top text-[11.5px] text-muted-foreground" },
      cell: (info) => (info.getValue() ? formatDateTime(info.getValue()) : "―"),
    }),
  ];
}

function LinkTarget({ link }: { link: LinkSummary }) {
  const { t } = useTranslation();
  return (
    <>
      {link.tool === "WebFetch" ? (
        <a className="text-primary break-all hover:underline" href={link.target} target="_blank" rel="noreferrer">
          {link.target}
        </a>
      ) : (
        <span className="text-foreground">
          <Pill tone="violet">{t("links.searchTag")}</Pill> {link.target}
        </span>
      )}
      {link.cited && (
        <div className="text-muted-foreground mt-1 text-[11.5px]">
          <Pill tone="cyan">{t("links.citedTag")}</Pill>{" "}
          {t("links.citedDetail", {
            title: link.title,
            places: (link.cited_in ?? []).join(t("links.roleSeparator")),
            checkedOn: link.checked_on,
          })}
        </div>
      )}
      {link.last_detail && link.last_outcome !== FETCHED && (
        <div className="text-destructive/80 mt-1 text-[11.5px] break-all">{link.last_detail}</div>
      )}
    </>
  );
}

function LinkOutcomes({ link }: { link: LinkSummary }) {
  const { t } = useTranslation();
  return (
    <>
      <div className="flex flex-wrap gap-1">
        {OUTCOMES.filter(({ value }) => (link.outcomes[value] ?? 0) > 0).map((outcome) => (
          <Pill key={outcome.id} tone={outcome.tone}>
            {t(`links.outcome.${outcome.id}`)} {link.outcomes[outcome.value]}
          </Pill>
        ))}
        {link.visits === 0 && <Pill tone="amber">{t("links.notVisited")}</Pill>}
      </div>
      {link.last_status !== null && (
        <div className="text-muted-foreground mt-1 font-mono text-[11px]">
          {t("links.lastStatus", { status: link.last_status })}
        </div>
      )}
    </>
  );
}
