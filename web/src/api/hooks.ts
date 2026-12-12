import { type QueryKey, useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { api } from "./client";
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
export const useBookSummary = (bookId: string | null) =>
  useLoaded(queryKeys.book(bookId ?? NO_BOOK), () => api.book(bookId ?? NO_BOOK), bookId !== null);
export const useIntake = (bookId: string) => useLoaded(queryKeys.intake(bookId), () => api.intake(bookId));
export const useDocuments = (bookId: string) => useLoaded(queryKeys.documents(bookId), () => api.documents(bookId));
export const useFinish = (bookId: string) => useLoaded(queryKeys.finish(bookId), () => api.finish(bookId));
export const useRevisions = (bookId: string) => useLoaded(queryKeys.revisions(bookId), () => api.revisions(bookId));
export const useLedger = (bookId: string) => useLoaded(queryKeys.ledger(bookId), () => api.ledger(bookId));
export const useChat = (bookId: string) => useLoaded(queryKeys.chat(bookId), () => api.chat(bookId));
export const useRuns = (bookId: string) => useLoaded(queryKeys.runs(bookId), () => api.runs(bookId));
/** 実行 1 つの様子（今のノード・グラフ）。スパンは読まない（本の概要の図が使う）。runId がなければ読まない */
export const useRunDetail = (bookId: string, runId: string | null) =>
  useLoaded(queryKeys.run(bookId, runId ?? ""), () => api.detail(bookId, runId ?? ""), runId !== null);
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
