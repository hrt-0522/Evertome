/** 最近開いた本（Console Home の「最近開いた本」。#515）。このブラウザに覚える。覚えられなくても動く */
const KEY = "evertome.recentBooks";
const LIMIT = 5;

export function recentBooks(): string[] {
  try {
    const value: unknown = JSON.parse(window.localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}

export function rememberBook(bookId: string) {
  const next = [bookId, ...recentBooks().filter((id) => id !== bookId)].slice(0, LIMIT);
  try {
    window.localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    // 覚えられなくても、今の画面では効く
  }
}
