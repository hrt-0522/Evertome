import { traceName } from "./i18n/vocab";
import { useTranslation } from "react-i18next";
import {
  Outlet,
  createRootRoute,
  createRoute,
  createRouter,
  redirect,
  useMatches,
  useParams,
} from "@tanstack/react-router";
import { createContext, useContext, useEffect } from "react";
import type { BookSummary } from "./api/models";
import { useTrace } from "./api/hooks";
import { useBook } from "./api/useBook";
import { useNow, useRunData } from "./api/useRunData";
import { ControlBar } from "./components/book/ControlBar";
import { AppShell } from "./components/layout/AppShell";
import { RunHeader } from "./components/layout/RunHeader";
import { RunTabs } from "./components/layout/RunTabs";
import { EmptyState } from "./components/ui/EmptyState";
import { guidePageOf } from "./lib/guide";
import {
  CHAPTER_TABS,
  type ChapterTab,
  type Section,
  TABS,
  type Platform,
  type Tab,
  parseChangesSearch,
  parseStatusSearch,
  parseTraceSearch,
} from "./lib/router";
import { BookPage } from "./pages/BookPage";
import { BookSettingsPage } from "./pages/BookSettingsPage";
import { ChapterPage } from "./pages/ChapterPage";
import { ChaptersPage } from "./pages/ChaptersPage";
import { BooksPage } from "./pages/BooksPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { DomainPage } from "./pages/DomainPage";
import { GuidePage } from "./pages/GuidePage";
import { FinishPage } from "./pages/FinishPage";
import { IntakePage } from "./pages/IntakePage";
import { LedgerPage } from "./pages/LedgerPage";
import { LinksPage } from "./pages/LinksPage";
import { MetricsPage } from "./pages/MetricsPage";
import { OutputsPage } from "./pages/OutputsPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ReleasesPage } from "./pages/ReleasesPage";
import { ChangesPage } from "./pages/ChangesPage";
import { RevisePage } from "./pages/RevisePage";
import { RolesPage } from "./pages/RolesPage";
import { RunsPage } from "./pages/RunsPage";
import { PlatformPage } from "./pages/PlatformPage";
import { ConsoleHomePage } from "./pages/ConsoleHomePage";
import { rememberBook } from "./lib/recentBooks";
import { ScoresPage } from "./pages/ScoresPage";
import { SettingsPage } from "./pages/SettingsPage";
import { StatusPage } from "./pages/StatusPage";
import { TraceDetailPage } from "./pages/TraceDetailPage";
import { TracePage } from "./pages/TracePage";
import { TracesPage } from "./pages/TracesPage";

/**
 * 画面の場所の木（TanStack Router。#353、ADR 0048・0049）。URL の形は lib/router.ts の頭にある。
 * 本の中のページは、本の枠（BookLayout）が本の状態を読み、左の案内とパンくずを出す。
 */

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
  interface StaticDataRouteOption {
    /** 左の案内で「今ここ」にする項目 */
    section?: Section;
    /** 基盤のトップ（section が platform のとき） */
    platform?: Platform;
  }
}

// ---- 本の枠 -----------------------------------------------------------------

interface BookContextValue {
  summary: BookSummary;
  reload: () => void;
}

const BookContext = createContext<BookContextValue | null>(null);

function useBookContext(): BookContextValue {
  const value = useContext(BookContext);
  if (!value) throw new Error("useBookContext must be used inside BookLayout");
  return value;
}

/** 今のページの項目（いちばん深いルートの staticData.section） */
function useSection(): Section {
  const matches = useMatches();
  for (let index = matches.length - 1; index >= 0; index -= 1) {
    const section = matches[index].staticData.section;
    if (section) return section;
  }
  return "book";
}

function BookLayout() {
  const { t } = useTranslation();
  const { bookId } = bookRoute.useParams();
  const { summary, error, reload } = useBook(bookId);
  const section = useSection();
  // Console Home の「最近開いた本」に覚える（#515）
  useEffect(() => rememberBook(bookId), [bookId]);
  const params = useParams({ strict: false });
  const withControlBar = section === "runs" || section === "run";
  const shell = {
    section,
    bookId,
    bookName: summary?.book.name,
    runId: params.runId,
    tab: section === "run" ? (params.tab as Tab | undefined) : undefined,
    chapterId: params.chapterId,
    chapterTab: section === "chapter" ? (params.tab as ChapterTab | undefined) : undefined,
    docId: params.docId ?? null,
  };
  if (!summary) {
    return (
      <AppShell {...shell}>
        {error ? (
          <EmptyState title={t("routes.bookUnreadable")}>{error}</EmptyState>
        ) : (
          <div className="text-muted-foreground text-[13px]">{t("common.loading")}</div>
        )}
      </AppShell>
    );
  }
  return (
    <AppShell
      {...shell}
      header={
        withControlBar ? (
          <div className={`mb-4 ${section === "runs" ? "mx-auto max-w-6xl" : ""}`}>
            <ControlBar summary={summary} onChange={reload} />
          </div>
        ) : undefined
      }
    >
      <BookContext.Provider value={{ summary, reload }}>
        <Outlet />
      </BookContext.Provider>
    </AppShell>
  );
}

function BookOverviewScreen() {
  const { summary, reload } = useBookContext();
  return <BookPage summary={summary} reload={reload} />;
}

function IntakeScreen() {
  const { summary, reload } = useBookContext();
  return <IntakePage summary={summary} reload={reload} />;
}

function DocumentsScreen() {
  const { bookId } = bookRoute.useParams();
  const { docId } = useParams({ strict: false });
  return <DocumentsPage bookId={bookId} docId={docId ?? null} />;
}

function RunsScreen() {
  const { bookId } = bookRoute.useParams();
  return <RunsPage bookId={bookId} />;
}

function ChaptersScreen() {
  const { bookId } = bookRoute.useParams();
  return <ChaptersPage bookId={bookId} />;
}

function ChapterScreen() {
  const { bookId, chapterId, tab } = chapterRoute.useParams();
  return <ChapterPage bookId={bookId} chapterId={chapterId} tab={tab} />;
}

function OutputsScreen() {
  const { summary } = useBookContext();
  return <OutputsPage summary={summary} />;
}

function ScoresScreen() {
  const { summary } = useBookContext();
  return <ScoresPage summary={summary} />;
}

function ReleasesScreen() {
  const { summary, reload } = useBookContext();
  return <ReleasesPage summary={summary} reload={reload} />;
}

function ChangesScreen() {
  const { bookId } = bookRoute.useParams();
  const search = changesRoute.useSearch();
  return <ChangesPage bookId={bookId} search={search} />;
}

function BookSettingsScreen() {
  const { summary, reload } = useBookContext();
  return <BookSettingsPage summary={summary} reload={reload} />;
}

function FinishScreen() {
  const { summary } = useBookContext();
  return <FinishPage summary={summary} />;
}

function RevisionsScreen() {
  const { summary, reload } = useBookContext();
  return <RevisePage summary={summary} reload={reload} />;
}

function LedgerScreen() {
  const { bookId } = bookRoute.useParams();
  return <LedgerPage bookId={bookId} />;
}

function LinksScreen() {
  const { bookId } = bookRoute.useParams();
  return <LinksPage bookId={bookId} />;
}

function RunScreen() {
  const { t } = useTranslation();
  const { bookId, runId, tab } = runRoute.useParams();
  const data = useRunData(bookId, runId);
  const now = useNow();
  const { detail, error, connected } = data;
  return (
    <>
      {detail ? <RunHeader run={detail.run} /> : null}
      <RunTabs bookId={bookId} runId={runId} tab={tab} connected={connected} />
      {error && <EmptyState title={t("routes.runUnreadable")}>{error}</EmptyState>}
      {!error && !detail && <div className="text-muted-foreground text-[13px]">{t("common.loading")}</div>}
      {detail && tab === "overview" && <OverviewPage data={data} now={now} />}
      {detail && tab === "trace" && <TracePage bookId={bookId} runId={runId} data={data} now={now} />}
      {detail && tab === "metrics" && <MetricsPage data={data} />}
      {detail && tab === "roles" && <RolesPage data={data} />}
      {detail && tab === "domain" && <DomainPage data={data} />}
    </>
  );
}

function StatusScreen() {
  const search = statusRoute.useSearch();
  return (
    <AppShell section="status">
      <StatusPage search={search} />
    </AppShell>
  );
}

function TracesScreen() {
  const search = tracesRoute.useSearch();
  return (
    <AppShell section="traces">
      <TracesPage search={search} />
    </AppShell>
  );
}

function TraceScreen() {
  const { t } = useTranslation();
  const { traceId } = traceRoute.useParams();
  const { book } = traceRoute.useSearch();
  const now = useNow();
  const { data: detail, error } = useTrace(book ?? "", traceId);
  return (
    <AppShell section="trace" traceBookId={book} traceLabel={detail ? traceName(detail.trace) : undefined}>
      {!book ? (
        <EmptyState title={t("routes.unknownBook")}>{t("routes.unknownBookHint")}</EmptyState>
      ) : error ? (
        <EmptyState title={t("routes.traceUnreadable")}>{error}</EmptyState>
      ) : detail ? (
        <TraceDetailPage bookId={book} detail={detail} now={now} />
      ) : (
        <div className="text-muted-foreground text-[13px]">{t("common.loading")}</div>
      )}
    </AppShell>
  );
}

function NotFoundScreen() {
  const { t } = useTranslation();
  return (
    <AppShell section="books">
      <EmptyState title={t("routes.notFound")}>{t("routes.notFoundHint")}</EmptyState>
    </AppShell>
  );
}

// ---- ルートの木 ---------------------------------------------------------------

const rootRoute = createRootRoute({ component: Outlet, notFoundComponent: NotFoundScreen });

// Console Home（#515、ADR 0100）。全部の本と 4 つの基盤の今を 1 枚で見せる
const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/",
  staticData: { section: "home" },
  component: () => (
    <AppShell section="home">
      <ConsoleHomePage />
    </AppShell>
  ),
});

const booksRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/books",
  staticData: { section: "books" },
  component: () => (
    <AppShell section="books">
      <BooksPage />
    </AppShell>
  ),
});

const settingsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/settings",
  staticData: { section: "settings" },
  component: () => (
    <AppShell section="settings">
      <SettingsPage />
    </AppShell>
  ),
});

// ユーザーガイド（同梱の使い方を読む。#487、ADR 0089）。/guide は目次、/guide/<ページ> は 1 ページ
function GuideScreen({ rest }: { rest?: string }) {
  const page = guidePageOf(rest);
  return (
    <AppShell section="guide">
      <GuidePage key={page} page={page} />
    </AppShell>
  );
}

const guideRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/guide",
  staticData: { section: "guide" },
  component: () => <GuideScreen />,
});

const guidePageRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/guide/$",
  staticData: { section: "guide" },
  component: function GuidePageScreen() {
    const { _splat } = guidePageRoute.useParams();
    return <GuideScreen rest={_splat} />;
  },
});

// 基盤のトップ（#511、ADR 0099）。AWS の各サービスのトップのように、基盤の中の案内と本ごとの入口を出す
function platformRoute<Path extends `/${Platform}`>(path: Path, platform: Platform) {
  return createRoute({
    getParentRoute: () => rootRoute,
    path,
    staticData: { section: "platform", platform },
    component: () => (
      <AppShell section="platform" platform={platform}>
        <PlatformPage platform={platform} />
      </AppShell>
    ),
  });
}
const generationRoute = platformRoute("/generation", "generation");
const evaluationRoute = platformRoute("/evaluation", "evaluation");
const observabilityRoute = platformRoute("/observability", "observability");
const deliveryRoute = platformRoute("/delivery", "delivery");

// 状態（全体の画面。全部の本を見張る。#379）。待ちの種類は URL の search に残す
const statusRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/status",
  staticData: { section: "status" },
  validateSearch: parseStatusSearch,
  component: StatusScreen,
});

// トレース（全体の画面。本で絞る。#349）。絞り込みは URL の search に残す
const tracesRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/traces",
  staticData: { section: "traces" },
  validateSearch: parseTraceSearch,
  component: TracesScreen,
});

const traceRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/traces/$traceId",
  staticData: { section: "trace" },
  validateSearch: (raw: Record<string, unknown>) => ({ book: parseTraceSearch(raw).book }),
  component: TraceScreen,
});

const bookRoute = createRoute({ getParentRoute: () => rootRoute, path: "/books/$bookId", component: BookLayout });

// 本の中のページ。path は型の決め手なので、1 つずつ文字のまま書く
const bookIndexRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "/",
  staticData: { section: "book" },
  component: BookOverviewScreen,
});
const intakeRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "requirements",
  staticData: { section: "intake" },
  component: IntakeScreen,
});
const documentsRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "documents",
  staticData: { section: "docs" },
  component: DocumentsScreen,
});
const documentRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "documents/$docId",
  staticData: { section: "docs" },
  component: DocumentsScreen,
});
const chaptersRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "chapters",
  staticData: { section: "chapters" },
  component: ChaptersScreen,
});
const chapterRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "chapters/$chapterId/$tab",
  staticData: { section: "chapter" },
  params: {
    parse: (raw: { chapterId: string; tab: string }) => ({
      chapterId: raw.chapterId,
      tab: (CHAPTER_TABS as string[]).includes(raw.tab) ? (raw.tab as ChapterTab) : ("draft" as ChapterTab),
    }),
    stringify: (params: { chapterId: string; tab: ChapterTab }) => ({ chapterId: params.chapterId, tab: params.tab }),
  },
  component: ChapterScreen,
});
// タブのない章の URL は「原稿」へ
const chapterWithoutTabRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "chapters/$chapterId",
  beforeLoad: ({ params }) => {
    throw redirect({
      to: "/books/$bookId/chapters/$chapterId/$tab",
      params: { bookId: params.bookId, chapterId: params.chapterId, tab: "draft" },
      replace: true,
    });
  },
});
const runsRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "runs",
  staticData: { section: "runs" },
  component: RunsScreen,
});
const outputsRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "outputs",
  staticData: { section: "outputs" },
  component: OutputsScreen,
});
const scoresRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "scores",
  staticData: { section: "scores" },
  component: ScoresScreen,
});
const releasesRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "releases",
  staticData: { section: "releases" },
  component: ReleasesScreen,
});
// 変更の記録（#239）。選んだ記録は URL の search に残す
const changesRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "changes",
  staticData: { section: "changes" },
  validateSearch: parseChangesSearch,
  component: ChangesScreen,
});
const bookSettingsRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "settings",
  staticData: { section: "bookSettings" },
  component: BookSettingsScreen,
});
const finishRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "finish",
  staticData: { section: "finish" },
  component: FinishScreen,
});
const revisionsRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "revisions",
  staticData: { section: "revise" },
  component: RevisionsScreen,
});
const ledgerRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "ledger",
  staticData: { section: "ledger" },
  component: LedgerScreen,
});
const linksRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "links",
  staticData: { section: "links" },
  component: LinksScreen,
});

const runRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "runs/$runId/$tab",
  staticData: { section: "run" },
  params: {
    parse: (raw: { runId: string; tab: string }) => ({
      runId: raw.runId,
      tab: (TABS as string[]).includes(raw.tab) ? (raw.tab as Tab) : ("overview" as Tab),
    }),
    stringify: (params: { runId: string; tab: Tab }) => ({ runId: params.runId, tab: params.tab }),
  },
  component: RunScreen,
});

// タブのない実行の URL は「概要」へ
const runWithoutTabRoute = createRoute({
  getParentRoute: () => bookRoute,
  path: "runs/$runId",
  beforeLoad: ({ params }) => {
    throw redirect({
      to: "/books/$bookId/runs/$runId/$tab",
      params: { bookId: params.bookId, runId: params.runId, tab: "overview" },
      replace: true,
    });
  },
});

const routeTree = rootRoute.addChildren([
  indexRoute,
  booksRoute,
  settingsRoute,
  statusRoute,
  generationRoute,
  evaluationRoute,
  observabilityRoute,
  deliveryRoute,
  tracesRoute,
  traceRoute,
  guideRoute,
  guidePageRoute,
  bookRoute.addChildren([
    bookIndexRoute,
    intakeRoute,
    documentsRoute,
    documentRoute,
    chaptersRoute,
    chapterWithoutTabRoute,
    chapterRoute,
    runsRoute,
    runWithoutTabRoute,
    runRoute,
    outputsRoute,
    scoresRoute,
    releasesRoute,
    changesRoute,
    bookSettingsRoute,
    finishRoute,
    revisionsRoute,
    ledgerRoute,
    linksRoute,
  ]),
]);

export const router = createRouter({ routeTree });
