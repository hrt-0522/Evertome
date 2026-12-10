// 詳細設計のページ：タブを切り替え、開いたタブの図だけを描く（隠れた図は文字の大きさを測れないため）。

(function () {
  "use strict";

  const generated = window.TC_DOCS.generated;
  const detailed = window.TC_DOCS.detailed;
  const diagrams = window.TC_DIAGRAMS;
  const html = diagrams.htmlElement;

  // ---- タブ ----

  const tabs = Array.from(document.querySelectorAll(".tab"));
  const renderers = {};
  const rendered = new Set();

  function openTab(name) {
    tabs.forEach((tab) => {
      const selected = tab.dataset.tab === name;
      tab.setAttribute("aria-selected", String(selected));
      document.getElementById(`panel-${tab.dataset.tab}`).hidden = !selected;
    });
    if (!rendered.has(name) && renderers[name]) {
      renderers[name]();
      rendered.add(name);
    }
    history.replaceState(null, "", `#${name}`);
  }

  tabs.forEach((tab) => tab.addEventListener("click", () => openTab(tab.dataset.tab)));

  function subTabs(container, items, onPick) {
    const bar = html("div", "sub-tabs");
    const buttons = items.map((item, index) => {
      const button = html("button", "sub-tab", item.title);
      button.type = "button";
      button.addEventListener("click", () => pick(index));
      bar.appendChild(button);
      return button;
    });
    container.appendChild(bar);
    function pick(index) {
      buttons.forEach((button, buttonIndex) => button.setAttribute("aria-pressed", String(buttonIndex === index)));
      onPick(items[index]);
    }
    return pick;
  }

  function layout(panel) {
    const description = html("p", "diagram-description");
    const key = html("ul", "diagram-key");
    const grid = html("div", "diagram-layout");
    const stage = html("div", "diagram-stage");
    const aside = html("aside", "diagram-aside");
    grid.appendChild(stage);
    grid.appendChild(aside);
    panel.appendChild(description);
    panel.appendChild(key);
    panel.appendChild(grid);
    return { description, key, stage, aside };
  }

  function keyItem(list, svgMarkup, text) {
    const item = document.createElement("li");
    item.innerHTML = `<svg width="34" height="12">${svgMarkup}</svg>`;
    item.appendChild(document.createTextNode(text));
    list.appendChild(item);
  }

  function listSection(aside, title, items) {
    if (!items.length) return;
    aside.appendChild(html("div", "hint", title));
    const list = html("ul");
    items.forEach((item) => list.appendChild(html("li", "", item)));
    aside.appendChild(list);
  }

  // ---- クラス図 ----

  renderers.classes = function () {
    const panel = document.getElementById("panel-classes");
    const parts = layout(panel);
    const legendColors = diagrams.LAYER_COLORS;
    keyItem(parts.key, '<line x1="2" y1="6" x2="30" y2="6" stroke="#e6e9ef" stroke-dasharray="5 4"/><path d="M24,1 L32,6 L24,11 z" fill="#10141b" stroke="#e6e9ef"/>', "約束を実装する");
    keyItem(parts.key, '<line x1="2" y1="6" x2="30" y2="6" stroke="#e6e9ef"/><path d="M24,1 L32,6 L24,11 z" fill="#10141b" stroke="#e6e9ef"/>', "継ぐ");
    keyItem(parts.key, '<line x1="8" y1="6" x2="30" y2="6" stroke="#a78bfa"/><path d="M1,6 L5,3 L9,6 L5,9 z" fill="#a78bfa"/>', "持つ（属性）");
    keyItem(parts.key, '<line x1="2" y1="6" x2="30" y2="6" stroke="#8a93a3" stroke-dasharray="5 4"/>', "使う・返す");
    Object.entries(legendColors).forEach(([layer, color]) => {
      keyItem(parts.key, `<rect x="2" y="2" width="28" height="8" rx="2" fill="none" stroke="${color}"/>`, layer);
    });
    keyItem(parts.key, '<rect x="2" y="2" width="28" height="8" rx="2" fill="none" stroke="#e6e9ef" stroke-dasharray="4 2"/>', "Protocol（約束）");

    function showClass(name, info) {
      parts.aside.innerHTML = "";
      parts.aside.appendChild(html("h3", "", name));
      parts.aside.appendChild(html("div", "hint", `${info.kind === "protocol" ? "Protocol　" : ""}${info.module}`));
      if (info.bases.length) parts.aside.appendChild(html("div", "hint", `継ぐもの：${info.bases.join("、")}`));
      if (info.summary) parts.aside.appendChild(html("p", "", info.summary));
      listSection(parts.aside, "属性", info.fields);
      listSection(parts.aside, "メソッド", info.methods);
    }

    const pick = subTabs(panel, detailed.classDiagrams, (diagram) => {
      parts.description.textContent = diagram.description;
      parts.stage.innerHTML = "";
      parts.aside.innerHTML = "";
      parts.aside.appendChild(html("p", "hint", "クラスを押すと、すべての属性とメソッドがここに出ます。属性とメソッドは今のコードから取り出したもの（scripts/build_docs_data.py）。"));
      diagrams.renderClassDiagram(parts.stage, diagram, generated.classes, showClass);
    });
    panel.insertBefore(panel.lastChild, parts.description);
    pick(0);
  };

  // ---- シーケンス図 ----

  renderers.sequences = function () {
    const panel = document.getElementById("panel-sequences");
    const parts = layout(panel);
    keyItem(parts.key, '<line x1="2" y1="6" x2="30" y2="6" stroke="#c6ccd6"/><path d="M24,2 L31,6 L24,10 z" fill="#c6ccd6"/>', "呼ぶ");
    keyItem(parts.key, '<line x1="2" y1="6" x2="30" y2="6" stroke="#7cb7ff"/><path d="M24,2 L31,6 L24,10" fill="none" stroke="#7cb7ff"/>', "裏で動かす（待たない）");
    keyItem(parts.key, '<line x1="2" y1="6" x2="30" y2="6" stroke="#8a93a3" stroke-dasharray="5 4"/><path d="M24,2 L31,6 L24,10" fill="none" stroke="#8a93a3"/>', "返す");
    let controller = null;
    const pick = subTabs(panel, detailed.sequences, (sequence) => {
      parts.description.textContent = "";
      parts.stage.innerHTML = "";
      parts.aside.innerHTML = "";
      parts.aside.appendChild(html("h3", "", sequence.title));
      const controls = html("div", "step-controls");
      const previous = html("button", "", "← 前へ");
      const next = html("button", "", "次へ →");
      const all = html("button", "", "すべて");
      [previous, next, all].forEach((button) => {
        button.type = "button";
        controls.appendChild(button);
      });
      parts.aside.appendChild(controls);
      const explain = html("div");
      parts.aside.appendChild(explain);
      controller = diagrams.renderSequence(parts.stage, sequence, explain);
      previous.addEventListener("click", () => controller.previous());
      next.addEventListener("click", () => controller.next());
      all.addEventListener("click", () => controller.show(null));
    });
    panel.insertBefore(panel.lastChild, parts.description);
    document.addEventListener("keydown", (event) => {
      if (document.getElementById("panel-sequences").hidden || !controller) return;
      if (event.key === "ArrowRight") controller.next();
      if (event.key === "ArrowLeft") controller.previous();
    });
    pick(0);
  };

  // ---- 状態遷移図 ----

  renderers.states = function () {
    const panel = document.getElementById("panel-states");
    const parts = layout(panel);
    parts.stage.parentElement.classList.add("wide");
    const actorLabels = { human: "人の操作", loop: "ループ・見回り", both: "人とループの両方" };
    Object.entries(diagrams.ACTOR_COLORS).forEach(([actor, color]) => {
      keyItem(parts.key, `<line x1="2" y1="6" x2="30" y2="6" stroke="${color}" stroke-width="2"/>`, actorLabels[actor]);
    });
    const pick = subTabs(panel, detailed.stateDiagrams, (diagram) => {
      parts.description.textContent = diagram.description;
      parts.stage.innerHTML = "";
      parts.aside.innerHTML = "";
      parts.aside.appendChild(html("h3", "", diagram.title));
      const list = html("ul");
      diagram.transitions.forEach((transition) => {
        list.appendChild(html("li", "", `${transition.from} → ${transition.to}：${transition.label}`));
      });
      parts.aside.appendChild(list);
      diagrams.renderStateDiagram(parts.stage, diagram);
    });
    panel.insertBefore(panel.lastChild, parts.description);
    pick(0);
  };

  // ---- フェーズのグラフ ----

  renderers.graphs = function () {
    const panel = document.getElementById("panel-graphs");
    const parts = layout(panel);
    keyItem(parts.key, '<rect x="2" y="2" width="28" height="8" rx="2" fill="none" stroke="#a78bfa"/>', "エージェント");
    keyItem(parts.key, '<rect x="2" y="2" width="28" height="8" rx="2" fill="none" stroke="#4ade80"/>', "関数（プログラム）");
    keyItem(parts.key, '<rect x="2" y="2" width="28" height="8" rx="2" fill="none" stroke="#2dd4bf" stroke-width="2"/>', "子グラフ");
    keyItem(parts.key, '<rect x="2" y="2" width="28" height="8" rx="4" fill="none" stroke="#94a3b8"/>', "終わり");
    keyItem(parts.key, '<line x1="2" y1="6" x2="30" y2="6" stroke="#f5c84b" stroke-dasharray="4 3"/>', "戻る・繰り返すエッジ");
    const items = generated.graphs.map((graph) => ({ ...graph, title: `${graph.label}（${graph.name}）` }));
    function showNode(node, role) {
      parts.aside.innerHTML = "";
      parts.aside.appendChild(html("h3", "", node.label || node.id));
      parts.aside.appendChild(html("div", "hint", `${node.id}　${node.kind}`));
      listSection(parts.aside, "返す札", node.outcomes);
      if (node.function) listSection(parts.aside, "関数", [node.function]);
      if (node.subgraph) listSection(parts.aside, "子グラフ", [node.subgraph]);
      if (role) {
        listSection(parts.aside, "役", [`${role.name}（${role.model}）`, role.structured ? "構造化した出力を返す" : "文章で返す"]);
        listSection(parts.aside, "道具", role.tools);
      }
    }
    let current = null;
    let showErrors = false;
    const toggle = html("label", "toggle");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    toggle.appendChild(checkbox);
    toggle.appendChild(document.createTextNode(" セッションのエラーの試し直し（*_error）も出す"));
    checkbox.addEventListener("change", () => {
      showErrors = checkbox.checked;
      draw(current);
    });
    function draw(graph) {
      current = graph;
      parts.stage.innerHTML = "";
      parts.aside.innerHTML = "";
      parts.aside.appendChild(html("p", "hint", "ノードを押すと、返す札・役・モデル・道具がここに出ます。"));
      const drawn = diagrams.renderPhaseGraph(parts.stage, graph, generated.roles, showNode, showErrors);
      const hidden = showErrors ? "" : `（試し直しのノード ${drawn.hiddenCount} 個を隠しています）`;
      parts.description.textContent = `入口：${graph.entry}。バージョン ${graph.version}。ノード ${graph.nodes.length}・エッジ ${graph.edges.length}${hidden}。今のコードから取り出して描いています。`;
    }
    const pick = subTabs(panel, items, draw);
    parts.key.after(toggle);
    panel.insertBefore(panel.lastChild, parts.description);
    pick(0);
  };

  // ---- モジュール一覧 ----

  renderers.modules = function () {
    const panel = document.getElementById("panel-modules");
    panel.appendChild(
      html("p", "diagram-description", "src/textbook_creator の下のすべての Python のモジュールと、モジュールの説明の 1 行目。層ごとに並べています（今のコードから取り出したもの）。")
    );
    const groups = new Map();
    generated.modules.forEach((module) => {
      const layer = module.path.split("/")[1].replace(/\.py$/, "");
      if (!groups.has(layer)) groups.set(layer, []);
      groups.get(layer).push(module);
    });
    const order = ["domain", "application", "workflow", "adapters", "entrypoints", "common"];
    const layers = [...order.filter((layer) => groups.has(layer)), ...[...groups.keys()].filter((layer) => !order.includes(layer))];
    layers.forEach((layer) => {
      const group = html("section", "module-group");
      const heading = html("h3");
      const swatch = html("span", "swatch");
      swatch.style.background = diagrams.LAYER_COLORS[layer] || "#94a3b8";
      heading.appendChild(swatch);
      heading.appendChild(document.createTextNode(`${layer}（${groups.get(layer).length}）`));
      group.appendChild(heading);
      const wrap = html("div", "table-wrap");
      const table = html("table");
      table.innerHTML = "<thead><tr><th>モジュール</th><th>説明</th></tr></thead>";
      const body = html("tbody");
      groups.get(layer).forEach((module) => {
        const row = html("tr");
        row.appendChild(html("td", "", module.path.replace(/^textbook_creator\//, "")));
        row.appendChild(html("td", "", module.summary || "—"));
        body.appendChild(row);
      });
      table.appendChild(body);
      wrap.appendChild(table);
      group.appendChild(wrap);
      panel.appendChild(group);
    });
  };

  const requested = location.hash.slice(1);
  openTab(tabs.some((tab) => tab.dataset.tab === requested) ? requested : "classes");
})();
