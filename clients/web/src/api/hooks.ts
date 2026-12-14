import { usageWindow } from "../lib/usage";
import { useTranslation } from "react-i18next";
import { i18n } from "../i18n";
import {
  type QueryKey,
  QueryObserver,
  useInfiniteQuery,
  useQueries,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useCallback } from "react";
import { api } from "./client";
import type { ChapterQuery, JobInfo, StatusQuery, TraceQuery } from "./models";
import { queryKeys } from "./queries";

/**
 * 画面が読む資源（TanStack Query。#352）。どれも queries.ts の鍵で控え、変化の知らせで読み直す。
 * 答えの型は client.ts の関数（＝ schema.d.ts）から決まる。
 */

export interface Loaded<Data> {
  data: Data | null;
  /** 読めなかったときの理由（Problem Details の detail） */
  error: string | null;
  loading: boolean;
  /** 読んでいる途中（読み直しも含む） */
  fetching: boolean;
  /** 今すぐ読み直す（「読み直す」のボタン） */
  reload: () => void;
}

function errorText(error: unknown): string | null {
  if (!error) return null;
  return error instanceof Error ? error.message : String(error);
}

function useLoaded<Data>(
  queryKey: QueryKey,
  queryFn: () => Promise<Data>,
  enabled = true,
  refetchInterval?: (data: Data | undefined) => number | false,
): Loaded<Data> {
  const query = useQuery<Data>({
    queryKey,
    queryFn,
    enabled,
    refetchInterval: (current) => (refetchInterval ? refetchInterval(current.state.data) : false),
  });
  const { refetch } = query;
  const reload = useCallback(() => void refetch(), [refetch]);
  return {
    data: query.data ?? null,
    error: errorText(query.error),
    loading: query.isPending && enabled,
    fetching: query.isFetching,
    reload,
  };
}

/** 操作の答え（読み直した形）を、その資源の控えに入れる */
export function useStore() {
  const queryClient = useQueryClient();
  return useCallback(
    <Data>(queryKey: QueryKey, value: Data) => {
      queryClient.setQueryData(queryKey, value);
    },
    [queryClient],
  );
}

/** 資源の控えを読み直させる（操作のあと、答えに中身がないとき） */
export function useInvalidate() {
  const queryClient = useQueryClient();
  return useCallback((queryKey: QueryKey) => void queryClient.invalidateQueries({ queryKey }), [queryClient]);
}

const NO_BOOK = "";

export const useSession = () => useLoaded(queryKeys.session(), api.session);
export const useServer = () => useLoaded(queryKeys.server(), api.health);
export const useAgentLogin = () => useLoaded(queryKeys.agentLogin(), api.loginStatus);
export const usePublishSettings = () => useLoaded(queryKeys.publishSettings(), api.publishSettings);
export const useBooks = () => useLoaded(queryKeys.books(), api.books);
/** 全部の本の状態（#379）。全体の案内のあなたの番の数も、絞らない形を読む */
export const useStatus = (filter: StatusQuery = {}) =>
  useLoaded(queryKeys.status(filter.wait ?? undefined), () => api.status(filter));
export const useBookSummary = (bookId: string | null) =>
  useLoaded(queryKeys.book(bookId ?? NO_BOOK), () => api.book(bookId ?? NO_BOOK), bookId !== null);
export const useIntake = (bookId: string) => useLoaded(queryKeys.intake(bookId), () => api.intake(bookId));
/** 計画の文書。画面の言語が変わったら、その言語で読み直す（キーに言語を足す。#460） */
export function useDocuments(bookId: string) {
  const { i18n: current } = useTranslation();
  const language = current.language === "en" ? "en" : "ja";
  return useLoaded([...queryKeys.documents(bookId), language], () => api.documents(bookId, language));
}
export const useFinish = (bookId: string) => useLoaded(queryKeys.finish(bookId), () => api.finish(bookId));
export const useRevisions = (bookId: string) => useLoaded(queryKeys.revisions(bookId), () => api.revisions(bookId));
export const useLedger = (bookId: string) => useLoaded(queryKeys.ledger(bookId), () => api.ledger(bookId));
export const useChat = (bookId: string) => useLoaded(queryKeys.chat(bookId), () => api.chat(bookId));
export const useRuns = (bookId: string) => useLoaded(queryKeys.runs(bookId), () => api.runs(bookId));

/**
 * 全部の本の実行（Console Home の費用。#515）。本ごとの控え（queryKeys.runs）を使うので、
 * 本の実行が増えた知らせで、その本の分だけ読み直す。読めた本の分だけ返す
 */
export function useLibraryRuns(bookIds: string[]) {
  return useQueries({
    queries: bookIds.map((bookId) => ({ queryKey: queryKeys.runs(bookId), queryFn: () => api.runs(bookId) })),
    combine: (results) => ({
      runs: results.flatMap((result) => result.data ?? []),
      loading: results.some((result) => result.isPending),
    }),
  });
}
/** 本と日ごとの費用（#541）。ホーム・本の Overview・観測のトップが同じ控えを使う */
export const useDailyUsage = (now: Date) => {
  const window = usageWindow(now);
  return useLoaded([...queryKeys.usage(), window.until, window.utc_offset_minutes], () => api.dailyUsage(window));
};
/** 本ごとの採点の推移（#514）。採点の控えの下（evaluations の知らせで一緒に読み直す） */
export function useScoreTrends(bookIds: string[]) {
  return useQueries({
    queries: bookIds.map((bookId) => ({
      queryKey: [...queryKeys.evaluations(bookId), "trend"] as const,
      queryFn: () => api.scoreTrend(bookId),
    })),
    combine: (results) => ({
      trends: new Map(bookIds.map((bookId, index) => [bookId, results[index]?.data?.points ?? []])),
      loading: results.some((result) => result.isPending),
    }),
  });
}
/** 実行 1 つの様子（今のノード・グラフ）。スパンは読まない（本の概要の図が使う）。runId がなければ読まない */
export const useRunDetail = (bookId: string, runId: string | null) =>
  useLoaded(queryKeys.run(bookId, runId ?? ""), () => api.detail(bookId, runId ?? ""), runId !== null);
/** 記録 1 件で変わった章（#239）。version がなければ読まない */
export const useVersionChanges = (bookId: string, version: string | null) =>
  useLoaded(
    queryKeys.versionChanges(bookId, version ?? ""),
    () => api.versionChanges(bookId, version ?? ""),
    version !== null,
  );
/** 記録 1 件での章 1 つの本文の差分（#239）。開いたときだけ読む */
export const useChapterDiff = (bookId: string, version: string, chapterId: string, open: boolean) =>
  useLoaded(queryKeys.chapterDiff(bookId, version, chapterId), () => api.chapterDiff(bookId, version, chapterId), open);
export const useBackup = (bookId: string) => useLoaded(queryKeys.backup(bookId), () => api.backup(bookId));
export const useDeployments = (bookId: string) =>
  useLoaded([...queryKeys.delivery(bookId), "deployments"], () => api.deployments(bookId));
export const usePublishConditions = (bookId: string) =>
  useLoaded([...queryKeys.delivery(bookId), "conditions"], () => api.publishConditions(bookId));
// LLM の採点は終わりの知らせがないので、動いているあいだだけ数秒おきに読み直す
const EVALUATION_POLL_MILLISECONDS = 3000;
export const useEvaluations = (bookId: string) =>
  useLoaded(
    queryKeys.evaluations(bookId),
    () => api.evaluations(bookId),
    true,
    (data) => (data?.llm_running ? EVALUATION_POLL_MILLISECONDS : false),
  );
/** 本ごとのリンク。bookId がなければ、本をまたいだ一覧 */
export const useLinks = (bookId: string | null) =>
  useLoaded(bookId ? queryKeys.links(bookId) : queryKeys.libraryLinks(), () =>
    bookId ? api.links(bookId) : api.libraryLinks(),
  );
export const useJob = (jobId: string | null) =>
  useLoaded(queryKeys.job(jobId ?? ""), () => api.job(jobId ?? ""), jobId !== null);

const ACTIVE_JOB_STATES: JobInfo["state"][] = ["queued", "running"];

/**
 * 受け付けた仕事（202。#149・#269）が終わるまで待つ関数を返す。数秒おきには読まず、仕事が進んだ知らせ
 * （job.updated が ["job"] を読み直させる）で読み直す。失敗・取り消しなら、その理由で Error にする。
 */
export function useAwaitJob() {
  const queryClient = useQueryClient();
  return useCallback(
    (accepted: JobInfo) =>
      new Promise<JobInfo>((resolve, reject) => {
        const observer = new QueryObserver<JobInfo>(queryClient, {
          queryKey: queryKeys.job(accepted.id),
          queryFn: () => api.job(accepted.id),
        });
        const unsubscribe = observer.subscribe((result) => {
          if (result.error) {
            unsubscribe();
            reject(result.error);
            return;
          }
          const job = result.data;
          if (!job || ACTIVE_JOB_STATES.includes(job.state)) return;
          unsubscribe();
          if (job.state === "succeeded") resolve(job);
          else reject(new Error(job.error ?? i18n.t("api.jobUnfinished")));
        });
      }),
    [queryClient],
  );
}

/**
 * 章の一覧（区切って読む。#359）。絞り込みはサーバーで行い、「もっと読む」で次のページを足す。
 * 章の進み具合・周の記録・修正項目が変わった知らせで、読んだページを全部読み直す。
 */
export function useChapters(bookId: string, filter: ChapterQuery) {
  const query = useInfiniteQuery({
    queryKey: [...queryKeys.chapters(bookId), "list", filter],
    queryFn: ({ pageParam }) => api.chapters(bookId, filter, pageParam ?? undefined),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next_cursor,
    placeholderData: (previous) => previous,
  });
  return {
    items: query.data?.pages.flatMap((page) => page.items) ?? null,
    counts: query.data?.pages.at(-1)?.counts ?? null,
    error: errorText(query.error),
    hasMore: query.hasNextPage,
    loadingMore: query.isFetchingNextPage,
    loadMore: query.fetchNextPage,
  };
}

export const useChapter = (bookId: string, chapterId: string) =>
  useLoaded(queryKeys.chapter(bookId, chapterId), () => api.chapter(bookId, chapterId));

/** 仕事の単位（章の 1 試行など）の一覧（区切って読む。#349）。本を選んでいなければ全部の本（#380） */
export function useTraces(bookId: string | null, filter: TraceQuery) {
  const query = useInfiniteQuery({
    queryKey: [...(bookId ? queryKeys.traces(bookId) : queryKeys.libraryTraces()), "list", filter],
    queryFn: ({ pageParam }) =>
      bookId ? api.traces(bookId, filter, pageParam ?? undefined) : api.libraryTraces(filter, pageParam ?? undefined),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next_cursor,
    placeholderData: (previous) => previous,
  });
  return {
    items: query.data?.pages.flatMap((page) => page.items) ?? null,
    error: errorText(query.error),
    hasMore: query.hasNextPage,
    loadingMore: query.isFetchingNextPage,
    loadMore: query.fetchNextPage,
  };
}

export const useTrace = (bookId: string, traceId: string) =>
  useLoaded(queryKeys.trace(bookId, traceId), () => api.trace(bookId, traceId));

/**
 * バージョンの記録（区切って読む。#148）。最初のページから順に読み、「さらに古い記録」で次のページを足す。
 * 記録が増えた知らせでは、読んだページを全部読み直す。
 */
export function useVersions(bookId: string) {
  const query = useInfiniteQuery({
    queryKey: queryKeys.versions(bookId),
    queryFn: ({ pageParam }) => api.versions(bookId, pageParam ?? undefined),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next_cursor,
  });
  return {
    entries: query.data?.pages.flatMap((page) => page.items) ?? null,
    error: errorText(query.error),
    hasOlder: query.hasNextPage,
    loadingOlder: query.isFetchingNextPage,
    loadOlder: query.fetchNextPage,
  };
}
