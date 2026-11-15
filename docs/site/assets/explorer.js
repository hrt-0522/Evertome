// 全体図と流れ：部品を列に並べ、選んだ流れの経路と手順を光らせる。
// データは data/architecture.js（window.TC_DOCS.architecture）。

(function () {
  "use strict";

  const NODE_WIDTH = 158;
  const NODE_HEIGHT = 50;
  const COLUMN_GAP = 24;
  const ROW_GAP = 16;
  const PADDING_X = 22;
  const HEADER_HEIGHT = 52;

  const data = window.TC_DOCS.architecture;
  const columnIndex = new Map(data.columns.map((column, index) => [column.id, index]));
  const componentById = new Map(data.components.map((component) => [component.id, component]));
  const kindLabel = new Map(data.kinds.map((kind) => [kind.id, kind.label]));

  const canvas = document.getElementById("canvas");
  const flowList = document.getElementById("flow-list");
  const stepList = document.getElementById("step-list");
  const detailPanel = document.getElementById("component-detail");
  const svgNamespace = "http://www.w3.org/2000/svg";

  let activeFlow = null;
  let selectedComponent = null;

  function kindColor(kind) {
    return `var(--kind-${kind})`;
  }

  function position(component) {
    const column = columnIndex.get(component.column);
    return {
      x: PADDING_X + column * (NODE_WIDTH + COLUMN_GAP),
      y: HEADER_HEIGHT + component.row * (NODE_HEIGHT + ROW_GAP),
    };
  }

  function element(tag, className, text) {
    const created = document.createElement(tag);
    if (className) created.className = className;
    if (text !== undefined) created.textContent = text;
    return created;
  }

  // ---- 図を組む ----

  const maxRow = Math.max(...data.components.map((component) => component.row));
  const canvasWidth = PADDING_X * 2 + data.columns.length * NODE_WIDTH + (data.columns.length - 1) * COLUMN_GAP;
  const canvasHeight = HEADER_HEIGHT + (maxRow + 1) * (NODE_HEIGHT + ROW_GAP) + 20;
  canvas.style.width = `${canvasWidth}px`;
  canvas.style.height = `${canvasHeight}px`;

  // 枠より図が広ければ、枠の幅に合わせて縮める（小さくしすぎない）
  const scaler = document.getElementById("canvas-scaler");
  function fitToWidth() {
    const available = scaler.parentElement.clientWidth;
    const scale = Math.max(0.78, Math.min(1, available / canvasWidth));
    canvas.style.transform = `scale(${scale})`;
    canvas.style.transformOrigin = "0 0";
    scaler.style.width = `${canvasWidth * scale}px`;
    scaler.style.height = `${canvasHeight * scale}px`;
  }
  window.addEventListener("resize", fitToWidth);
  fitToWidth();

  data.columns.forEach((column, index) => {
    const left = PADDING_X + index * (NODE_WIDTH + COLUMN_GAP);
    const band = element("div", "column-band");
    band.style.left = `${left + NODE_WIDTH + COLUMN_GAP / 2}px`;
    canvas.appendChild(band);
    const label = element("div", "column-label", column.label);
    if (column.folder) label.appendChild(element("span", "folder", column.folder));
    label.style.left = `${left}px`;
    canvas.appendChild(label);
  });

  const svg = document.createElementNS(svgNamespace, "svg");
  svg.setAttribute("class", "wires");
  svg.setAttribute("width", canvasWidth);
  svg.setAttribute("height", canvasHeight);
  svg.innerHTML =
    '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">' +
    '<path d="M0,0 L10,5 L0,10 z" fill="#f5c84b"></path></marker></defs>';
  canvas.appendChild(svg);

  const nodeElements = new Map();
  data.components.forEach((component) => {
    const { x, y } = position(component);
    const button = element("button", "node");
    button.type = "button";
    button.style.left = `${x}px`;
    button.style.top = `${y}px`;
    button.style.width = `${NODE_WIDTH}px`;
    button.style.height = `${NODE_HEIGHT}px`;
    button.style.setProperty("--kind", kindColor(component.column));
    button.appendChild(element("span", "name", component.name));
    button.appendChild(element("span", "sub", component.sub));
    button.title = component.description;
    button.addEventListener("click", () => selectComponent(component.id));
    canvas.appendChild(button);
    nodeElements.set(component.id, button);
  });

  // ---- 線 ----

  function anchors(from, to) {
    const start = position(from);
    const end = position(to);
    const fromColumn = columnIndex.get(from.column);
    const toColumn = columnIndex.get(to.column);
    if (fromColumn === toColumn) {
      // 同じ列：右に膨らむ弧
      return {
        sx: start.x + NODE_WIDTH,
        sy: start.y + NODE_HEIGHT / 2,
        ex: end.x + NODE_WIDTH,
        ey: end.y + NODE_HEIGHT / 2,
        sameColumn: true,
      };
    }
    const forward = toColumn > fromColumn;
    return {
      sx: forward ? start.x + NODE_WIDTH : start.x,
      sy: start.y + NODE_HEIGHT / 2,
      ex: forward ? end.x : end.x + NODE_WIDTH,
      ey: end.y + NODE_HEIGHT / 2,
      sameColumn: false,
      forward,
    };
  }

  function cubicPoint(p0, p1, p2, p3, t) {
    const u = 1 - t;
    return u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3;
  }

  function wirePath(from, to, offset) {
    const a = anchors(from, to);
    let c1x;
    let c1y;
    let c2x;
    let c2y;
    if (a.sameColumn) {
      const bulge = 46 + Math.abs(a.ey - a.sy) * 0.12 + offset;
      c1x = a.sx + bulge;
      c1y = a.sy;
      c2x = a.ex + bulge;
      c2y = a.ey;
    } else {
      const reach = Math.max(40, Math.abs(a.ex - a.sx) * 0.45);
      const direction = a.forward ? 1 : -1;
      c1x = a.sx + reach * direction;
      c1y = a.sy + offset;
      c2x = a.ex - reach * direction;
      c2y = a.ey + offset;
    }
    const t = 0.5;
    return {
      d: `M${a.sx},${a.sy} C${c1x},${c1y} ${c2x},${c2y} ${a.ex},${a.ey}`,
      badgeX: cubicPoint(a.sx, c1x, c2x, a.ex, t),
      badgeY: cubicPoint(a.sy, c1y, c2y, a.ey, t),
    };
  }

  function drawWires(flow) {
    svg.querySelectorAll(".wire, .wire-badge").forEach((old) => old.remove());
    if (!flow) return;
    const pairCounts = new Map();
    const badges = [];
    flow.steps.forEach((step, index) => {
      const key = [step.from, step.to].sort().join("|");
      const seen = pairCounts.get(key) || 0;
      pairCounts.set(key, seen + 1);
      const offset = seen === 0 ? 0 : (seen % 2 === 1 ? 1 : -1) * Math.ceil(seen / 2) * 14;
      const path = wirePath(componentById.get(step.from), componentById.get(step.to), offset);
      const wire = document.createElementNS(svgNamespace, "path");
      wire.setAttribute("class", "wire");
      wire.setAttribute("d", path.d);
      wire.setAttribute("marker-end", "url(#arrow)");
      wire.dataset.step = String(index);
      svg.appendChild(wire);
      badges.push({ x: path.badgeX, y: path.badgeY, index });
    });
    // 番号は線の上に描く（重なったら少しずらす）
    const placed = [];
    badges.forEach((badge) => {
      let { x, y } = badge;
      while (placed.some((other) => Math.hypot(other.x - x, other.y - y) < 20)) {
        y += 20;
      }
      placed.push({ x, y });
      const group = document.createElementNS(svgNamespace, "g");
      group.setAttribute("class", "wire-badge");
      group.dataset.step = String(badge.index);
      group.innerHTML = `<circle cx="${x}" cy="${y}" r="10"></circle><text x="${x}" y="${y}">${badge.index + 1}</text>`;
      svg.appendChild(group);
    });
  }

  // ---- 流れを選ぶ ----

  function renderFlowList() {
    flowList.innerHTML = "";
    data.flows.forEach((flow) => {
      const button = element("button", "flow-button");
      button.type = "button";
      button.setAttribute("aria-pressed", String(activeFlow === flow));
      button.appendChild(element("strong", "", flow.title));
      button.appendChild(element("span", "", flow.description));
      button.addEventListener("click", () => selectFlow(activeFlow === flow ? null : flow));
      flowList.appendChild(button);
    });
    const clear = element("button", "clear-button", "選択を外す");
    clear.type = "button";
    clear.addEventListener("click", () => selectFlow(null));
    flowList.appendChild(clear);
  }

  function focusStep(index) {
    const focused = index !== null;
    canvas.classList.toggle("step-focus", focused);
    svg.classList.toggle("step-focus", focused);
    svg.querySelectorAll("[data-step]").forEach((item) => {
      item.classList.toggle("focus", focused && item.dataset.step === String(index));
    });
    stepList.querySelectorAll(".step").forEach((item, itemIndex) => {
      item.classList.toggle("focus", itemIndex === index);
    });
    nodeElements.forEach((node) => node.classList.remove("focus"));
    if (focused) {
      const step = activeFlow.steps[index];
      nodeElements.get(step.from).classList.add("focus");
      nodeElements.get(step.to).classList.add("focus");
    }
  }

  function renderSteps() {
    stepList.innerHTML = "";
    if (!activeFlow) {
      stepList.appendChild(
        element("p", "hint", "右上の「流れ」を選ぶと、通る部品と、手順ごとに渡すものが出ます。部品を押すと、その部品の説明が出ます。")
      );
      return;
    }
    activeFlow.steps.forEach((step, index) => {
      const item = element("div", "step");
      item.appendChild(element("div", "number", String(index + 1)));
      const body = element("div");
      const from = componentById.get(step.from).name;
      const to = componentById.get(step.to).name;
      body.appendChild(element("div", "route", `${from} → ${to}`));
      body.appendChild(element("div", "title", step.title));
      body.appendChild(element("div", "detail", step.detail));
      item.appendChild(body);
      item.addEventListener("mouseenter", () => focusStep(index));
      item.addEventListener("mouseleave", () => focusStep(null));
      stepList.appendChild(item);
    });
  }

  function selectFlow(flow) {
    activeFlow = flow;
    const inFlow = new Set();
    if (flow) {
      flow.steps.forEach((step) => {
        inFlow.add(step.from);
        inFlow.add(step.to);
      });
    }
    canvas.classList.toggle("flow-active", Boolean(flow));
    nodeElements.forEach((node, id) => node.classList.toggle("on", inFlow.has(id)));
    drawWires(flow);
    renderFlowList();
    renderSteps();
    focusStep(null);
    const hash = flow ? `#flow=${flow.id}` : "#";
    if (location.hash !== hash) history.replaceState(null, "", hash === "#" ? location.pathname : hash);
  }

  // ---- 部品の説明 ----

  function selectComponent(id) {
    selectedComponent = selectedComponent === id ? null : id;
    nodeElements.forEach((node, nodeId) => node.classList.toggle("selected", nodeId === selectedComponent));
    detailPanel.innerHTML = "";
    if (!selectedComponent) {
      detailPanel.appendChild(element("p", "hint", "部品を押すと、ここに説明とコードの場所が出ます。"));
      return;
    }
    const component = componentById.get(selectedComponent);
    detailPanel.appendChild(element("h3", "", component.name));
    detailPanel.appendChild(element("div", "kind", `${kindLabel.get(component.column)}　${component.sub}`));
    detailPanel.appendChild(element("p", "", component.description));
    if (component.code.length) {
      const paths = element("ul", "paths");
      component.code.forEach((path) => paths.appendChild(element("li", "", path)));
      detailPanel.appendChild(paths);
    }
    const flows = data.flows.filter((flow) =>
      flow.steps.some((step) => step.from === component.id || step.to === component.id)
    );
    if (flows.length) {
      detailPanel.appendChild(element("p", "hint", "通る流れ："));
      const list = element("ul");
      flows.forEach((flow) => {
        const item = element("li");
        const link = element("a", "", flow.title);
        link.href = `#flow=${flow.id}`;
        link.addEventListener("click", (event) => {
          event.preventDefault();
          selectFlow(flow);
        });
        item.appendChild(link);
        list.appendChild(item);
      });
      detailPanel.appendChild(list);
    }
  }

  // ---- はじめ ----

  const legend = document.getElementById("legend");
  data.kinds.forEach((kind) => {
    const item = element("li");
    const swatch = element("span", "swatch");
    swatch.style.background = kindColor(kind.id);
    item.appendChild(swatch);
    item.appendChild(document.createTextNode(kind.label));
    legend.appendChild(item);
  });

  const requested = new URLSearchParams(location.hash.slice(1)).get("flow");
  selectFlow(data.flows.find((flow) => flow.id === requested) || null);
  selectComponent(null);
})();
