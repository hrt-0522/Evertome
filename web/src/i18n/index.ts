import i18next from "i18next";
import { initReactI18next } from "react-i18next";
import { en } from "./locales/en";
import { ja } from "./locales/ja";

/**
 * 画面の多言語化（#394・#429、ADR 0074）。辞書は locales/ に言語ごとに置き、日本語が正本。
 * 初めの言語はブラウザの言語で決め、全体の Settings で選んだ言語はこのブラウザに覚える。
 */

export const LANGUAGES = ["ja", "en"] as const;
export type Language = (typeof LANGUAGES)[number];

/** 言語の名前は、その言語で書く（選ぶ人が読める名前。定番の形） */
export const LANGUAGE_NAMES: Record<Language, string> = { ja: "日本語", en: "English" }; // i18n-ignore（言語の名前はその言語で書く）

export const LANGUAGE_KEY = "textbook-creator.language";

export const resources = { ja: { translation: ja }, en: { translation: en } } as const;

/** 覚えた言語があればそれ、なければブラウザの言語（ja で始まれば日本語、ほかは英語） */
export function initialLanguage(stored: string | null, browserLanguages: readonly string[]): Language {
  if (stored && (LANGUAGES as readonly string[]).includes(stored)) return stored as Language;
  const first = browserLanguages[0] ?? "ja";
  return first.toLowerCase().startsWith("ja") ? "ja" : "en";
}

function readStored(): string | null {
  try {
    return window.localStorage.getItem(LANGUAGE_KEY);
  } catch {
    return null;
  }
}

function browserLanguages(): readonly string[] {
  if (typeof navigator === "undefined") return [];
  return navigator.languages?.length ? navigator.languages : [navigator.language];
}

export const i18n = i18next.createInstance();

void i18n.use(initReactI18next).init({
  resources,
  lng: initialLanguage(readStored(), browserLanguages()),
  fallbackLng: "ja",
  interpolation: { escapeValue: false }, // React が逃がす
  initAsync: false,
});

if (typeof document !== "undefined") document.documentElement.lang = i18n.language;

/** 言語を選ぶ：覚えて、画面と <html lang> を切り替える */
export async function setLanguage(language: Language): Promise<void> {
  try {
    window.localStorage.setItem(LANGUAGE_KEY, language);
  } catch {
    // 覚えられなくても、この画面の間は切り替える
  }
  await i18n.changeLanguage(language);
  document.documentElement.lang = language;
}

export function currentLanguage(): Language {
  return (LANGUAGES as readonly string[]).includes(i18n.language) ? (i18n.language as Language) : "ja";
}
