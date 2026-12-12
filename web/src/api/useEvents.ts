import { useEffect, useRef, useSyncExternalStore } from "react";
import { api } from "./client";
import type { EventMessage, EventType } from "./types";

/**
 * 変化のイベント（/api/v1/events の SSE）の受け取りを 1 か所にまとめる（#150）。
 *
 * 画面全体で 1 本だけつなぐ。各画面は「どの本の、どの種類の知らせで読み直すか」だけを書く。
 * つなぐ前に今の番号を受け取り、その続きから流してもらうので、読んだあとの変化を取りこぼさない。
 * 切れたら、ブラウザが最後に受けた番号を付けてつなぎ直す。サーバーが覚えていない範囲なら
 * resync が届くので、全部の画面が読み直す。
 */

type Listener = (event: EventMessage | null) => void; // null は resync（全部を読み直す）

const listeners = new Set<Listener>();
const connectionListeners = new Set<(connected: boolean) => void>();
let source: EventSource | null = null;
let starting = false;
let connected = false;

const EVENT_TYPES: EventType[] = [
  "book.updated",
  "loop.changed",
  "run.updated",
  "run.spans_appended",
  "job.updated",
  "intake.updated",
  "chat.updated",
  "revisions.updated",
  "ledger.updated",
  "versions.updated",
  "notification.created",
  "server.updated",
];

function setConnected(value: boolean) {
  connected = value;
  connectionListeners.forEach((listener) => listener(value));
}

function deliver(event: EventMessage | null) {
  listeners.forEach((listener) => listener(event));
}

async function connect() {
  if (source || starting || typeof EventSource === "undefined") return;
  starting = true;
  try {
    const { last_event_id } = await api.events();
    if (listeners.size === 0) return;
    source = new EventSource(api.eventStreamUrl(last_event_id));
    source.onopen = () => setConnected(true);
    source.onerror = () => {
      setConnected(false);
      // つなぎ直しをやめた（サーバーが流れを断った）。少し待ってから作り直し、全部を読み直す
      if (source?.readyState === EventSource.CLOSED) {
        source = null;
        window.setTimeout(() => {
          if (listeners.size === 0) return;
          void connect().then(() => deliver(null));
        }, 3000);
      }
    };
    for (const type of EVENT_TYPES) {
      source.addEventListener(type, (message) => deliver(JSON.parse((message as MessageEvent).data)));
    }
    source.addEventListener("resync", () => deliver(null));
  } catch {
    // サーバーに届かない。少し待ってから、もう一度つなぎ、全部を読み直す
    window.setTimeout(() => {
      if (listeners.size > 0) void connect().then(() => deliver(null));
    }, 3000);
  } finally {
    starting = false;
  }
}

function disconnect() {
  source?.close();
  source = null;
  setConnected(false);
}

function subscribe(listener: Listener): () => void {
  listeners.add(listener);
  void connect();
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) disconnect();
  };
}

export interface EventFilter {
  /** この本の知らせだけ（null・undefined なら、どの本でも） */
  bookId?: string | null;
  types: EventType[];
}

/** 合う知らせが来たら handle を呼ぶ（resync のときは null で呼ぶ）。 */
export function useEvents(filter: EventFilter, handle: (event: EventMessage | null) => void) {
  const handleRef = useRef(handle);
  useEffect(() => {
    handleRef.current = handle;
  });
  const { bookId } = filter;
  const typesKey = filter.types.join(",");

  useEffect(() => {
    const types = new Set(typesKey.split(","));
    return subscribe((event) => {
      if (event === null) return handleRef.current(null);
      if (!types.has(event.type)) return;
      if (bookId && event.book_id !== null && event.book_id !== bookId) return;
      handleRef.current(event);
    });
  }, [bookId, typesKey]);
}

/**
 * 合う知らせが来たら reload を呼ぶ。続けて来た知らせは delayMs の間まとめて 1 回にする
 * （ループが書いている間は、同じファイルが何度も変わる）。
 */
export function useReloadOn(filter: EventFilter, reload: () => void, delayMs = 300) {
  const timer = useRef<number | null>(null);
  const reloadRef = useRef(reload);
  useEffect(() => {
    reloadRef.current = reload;
  });
  useEffect(
    () => () => {
      if (timer.current) window.clearTimeout(timer.current);
    },
    [],
  );
  useEvents(filter, () => {
    if (timer.current) window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => reloadRef.current(), delayMs);
  });
}

/** イベントの流れにつながっているか（つながっていない間は、画面の中身が古いかもしれない）。 */
export function useEventsConnected(): boolean {
  // 描いてから受け取りを登録するまでの間につながっても取りこぼさないよう、外の状態として読む
  // （useState に写すと、その間の変化を見落とし「接続していない」のままになった。#353）
  return useSyncExternalStore(subscribeConnection, () => connected);
}

function subscribeConnection(listener: () => void): () => void {
  connectionListeners.add(listener);
  return () => {
    connectionListeners.delete(listener);
  };
}
