import { useCallback, useState } from "react";

/** 画面の並び（ペインの幅・開け閉め）を、このブラウザに覚えておく。
 *  保存できない環境（プライベートブラウズなど）でも、覚えないだけで動く。 */
function read(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string) {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // 覚えられなくても、今の画面では効く
  }
}

export function useStoredBoolean(key: string, initial: boolean) {
  const [value, setValue] = useState(() => {
    const saved = read(key);
    return saved === null ? initial : saved === "1";
  });
  const change = useCallback(
    (next: boolean) => {
      setValue(next);
      write(key, next ? "1" : "0");
    },
    [key],
  );
  return [value, change] as const;
}

export function useStoredNumber(key: string, initial: number) {
  const [value, setValue] = useState(() => {
    const saved = Number(read(key));
    return Number.isFinite(saved) && saved > 0 ? saved : initial;
  });
  const change = useCallback(
    (next: number) => {
      setValue(next);
      write(key, String(Math.round(next)));
    },
    [key],
  );
  return [value, change] as const;
}
