/** 名前を変える前（Textbook Creator）の画面の控えを、新しい名前に移す（ADR 0075・#445）。
 *  textbook-creator.<名前> を evertome.<名前> にする。新しい名前の控えがあれば、そちらを残す。
 *  ほかの部品より先に、一度だけ動かす（main.tsx の最初の import）。 */

const LEGACY_PREFIX = "textbook-creator.";
const PREFIX = "evertome.";

type KeyedStorage = Pick<Storage, "length" | "key" | "getItem" | "setItem" | "removeItem">;

export function moveLegacyKeys(storage: KeyedStorage) {
  const legacyKeys: string[] = [];
  for (let index = 0; index < storage.length; index++) {
    const key = storage.key(index);
    if (key?.startsWith(LEGACY_PREFIX)) legacyKeys.push(key);
  }
  for (const legacyKey of legacyKeys) {
    const key = PREFIX + legacyKey.slice(LEGACY_PREFIX.length);
    const value = storage.getItem(legacyKey);
    if (storage.getItem(key) === null && value !== null) storage.setItem(key, value);
    storage.removeItem(legacyKey);
  }
}

try {
  if (typeof window !== "undefined") moveLegacyKeys(window.localStorage);
} catch {
  // 控えを使えない環境（プライベートブラウズなど）では、移さずに進む
}
