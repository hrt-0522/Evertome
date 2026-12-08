import { useBook } from "./api/useBook";
import { useNow, useRunData } from "./api/useRunData";
import { AppShell, type Section } from "./components/layout/AppShell";
import { RunHeader } from "./components/layout/RunHeader";
import { ControlBar } from "./components/book/ControlBar";
import { EmptyState } from "./components/ui/EmptyState";
import { useRoute } from "./lib/router";
import { DocumentsPage } from "./pages/DocumentsPage";
import { DomainPage } from "./pages/DomainPage";
import { IntakePage } from "./pages/IntakePage";
import { MetricsPage } from "./pages/MetricsPage";
import { OutputsPage } from "./pages/OutputsPage";
import { OverviewPage } from "./pages/OverviewPage";
import { FinishPage } from "./pages/FinishPage";
import { LedgerPage } from "./pages/LedgerPage";
import { LinksPage } from "./pages/LinksPage";
import { RevisePage } from "./pages/RevisePage";
import { BookPage } from "./pages/BookPage";
import { BooksPage } from "./pages/BooksPage";
import { RolesPage } from "./pages/RolesPage";
import { RunsPage } from "./pages/RunsPage";
import { TracePage } from "./pages/TracePage";

export function App() {
  const route = useRoute();
  const bookId = route.page === "books" ? null : route.bookId;
  const runId = route.page === "run" ? route.runId : null;
  const { summary, error: projectError, reload } = useBook(bookId);
  const data = useRunData(bookId, runId);
  const now = useNow();

  if (route.page === "books") {
    return (
      <AppShell section="books">
        <BooksPage />
      </AppShell>
    );
  }

  const shell = {
    section: route.page as Section,
    bookId: route.bookId,
    bookName: summary?.book.name,
  };

  if (!summary) {
    return (
      <AppShell {...shell}>
        {projectError ? (
          <EmptyState title="本を読めませんでした">{projectError}</EmptyState>
        ) : (
          <div className="text-[13px] text-slate-500">読み込み中…</div>
        )}
      </AppShell>
    );
  }

  if (route.page === "book") {
    return (
      <AppShell {...shell}>
        <BookPage summary={summary} reload={reload} />
      </AppShell>
    );
  }
  if (route.page === "intake") {
    return (
      <AppShell {...shell}>
        <IntakePage summary={summary} reload={reload} />
      </AppShell>
    );
  }
  if (route.page === "docs") {
    return (
      <AppShell {...shell}>
        <DocumentsPage bookId={route.bookId} docId={route.docId} />
      </AppShell>
    );
  }
  if (route.page === "outputs") {
    return (
      <AppShell {...shell}>
        <OutputsPage summary={summary} reload={reload} />
      </AppShell>
    );
  }
  if (route.page === "finish") {
    return (
      <AppShell {...shell}>
        <FinishPage summary={summary} />
      </AppShell>
    );
  }
  if (route.page === "revise") {
    return (
      <AppShell {...shell}>
        <RevisePage summary={summary} reload={reload} />
      </AppShell>
    );
  }
  if (route.page === "ledger") {
    return (
      <AppShell {...shell}>
        <LedgerPage bookId={route.bookId} />
      </AppShell>
    );
  }
  if (route.page === "links") {
    return (
      <AppShell {...shell}>
        <LinksPage bookId={route.bookId} />
      </AppShell>
    );
  }
  if (route.page === "runs") {
    return (
      <AppShell
        {...shell}
        header={
          <div className="mx-auto mb-4 max-w-6xl">
            <ControlBar summary={summary} onChange={reload} />
          </div>
        }
      >
        <RunsPage bookId={route.bookId} />
      </AppShell>
    );
  }

  const { detail, error, connected } = data;
  return (
    <AppShell
      {...shell}
      runId={route.runId}
      tab={route.tab}
      connected={connected}
      header={
        <>
          <div className="mb-4">
            <ControlBar summary={summary} onChange={reload} />
          </div>
          {detail ? <RunHeader run={detail.run} /> : null}
        </>
      }
    >
      {error && <EmptyState title="実行を読めませんでした">{error}</EmptyState>}
      {!error && !detail && <div className="text-[13px] text-slate-500">読み込み中…</div>}
      {detail && route.tab === "overview" && <OverviewPage data={data} now={now} />}
      {detail && route.tab === "trace" && <TracePage bookId={route.bookId} runId={route.runId} data={data} now={now} />}
      {detail && route.tab === "metrics" && <MetricsPage data={data} />}
      {detail && route.tab === "roles" && <RolesPage data={data} />}
      {detail && route.tab === "domain" && <DomainPage data={data} />}
    </AppShell>
  );
}
