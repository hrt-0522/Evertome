import "./lib/legacyStorage"; // 名前を変える前の画面の控えを移す（#445）。言語の控えを読む前に動かす
import "./i18n"; // 画面の言語（#429）。部品より先に用意する
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { createQueryClient, useInvalidateOnEvents } from "./api/queries";
import { legacyHashToPath } from "./lib/router";
import { router } from "./routes";
import { SessionGate } from "./components/layout/SessionGate";
// 書体はアプリに入れて配る（外の Google Fonts につながない。#275）
import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "@fontsource-variable/noto-sans-jp";
import "./styles.css";

// 古い #/ のブックマークは、新しいパスに置き換えてから開く（#353）
const legacyPath = legacyHashToPath(window.location.hash);
if (legacyPath) window.history.replaceState(null, "", `${legacyPath}${window.location.search}`);

const queryClient = createQueryClient();

/** 変化の知らせで控えを読み直す（画面全体で 1 つ。#352） */
function EventsToQueries() {
  useInvalidateOnEvents();
  return null;
}

const root = document.getElementById("root");
if (!root) throw new Error("#root is missing");
createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <SessionGate>
        <EventsToQueries />
        <RouterProvider router={router} />
      </SessionGate>
    </QueryClientProvider>
  </StrictMode>,
);
