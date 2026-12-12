import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "@tanstack/react-router";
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

const root = document.getElementById("root");
if (!root) throw new Error("#root がありません");
createRoot(root).render(
  <StrictMode>
    <SessionGate>
      <RouterProvider router={router} />
    </SessionGate>
  </StrictMode>,
);
