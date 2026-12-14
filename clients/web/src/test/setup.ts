// 部品を描くテスト（jsdom）の下ごしらえ（#369）。jest-dom の確かめ方を足し、描いたものを毎回片付ける
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => cleanup());

// テストは日本語の画面で確かめる（jsdom・Node のブラウザの言語は en-US。#429）
const { i18n } = await import("../i18n");
await i18n.changeLanguage("ja");
