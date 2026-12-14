import { describe, expect, it } from "vitest";
import { moveLegacyKeys } from "./legacyStorage";

/** localStorage の代わり（getItem・setItem・removeItem・key・length だけ） */
function fakeStorage(entries: Record<string, string>) {
  const map = new Map(Object.entries(entries));
  return {
    get length() {
      return map.size;
    },
    key: (index: number) => [...map.keys()][index] ?? null,
    getItem: (key: string) => map.get(key) ?? null,
    setItem: (key: string, value: string) => void map.set(key, value),
    removeItem: (key: string) => void map.delete(key),
    entries: () => Object.fromEntries(map),
  };
}

describe("名前を変える前の画面の控えを移す（ADR 0075・#445）", () => {
  it("textbook-creator.* を evertome.* に移し、古い方を消す", () => {
    const storage = fakeStorage({ "textbook-creator.nav.width": "260", other: "x" });
    moveLegacyKeys(storage);
    expect(storage.entries()).toEqual({ "evertome.nav.width": "260", other: "x" });
  });

  it("新しい名前の控えがあれば、そちらを残す", () => {
    const storage = fakeStorage({
      "textbook-creator.language": "ja",
      "evertome.language": "en",
    });
    moveLegacyKeys(storage);
    expect(storage.entries()).toEqual({ "evertome.language": "en" });
  });
});
