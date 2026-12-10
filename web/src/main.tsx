import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
// 書体はアプリに入れて配る（外の Google Fonts につながない。#275）
import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "@fontsource-variable/noto-sans-jp";
import "./styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("#root がありません");
createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
