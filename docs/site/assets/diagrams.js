// 詳細設計の図（クラス図・シーケンス図・状態遷移図・フェーズのグラフ）を、データから SVG で描く。
// 手で書くデータは data/detailed.js、コードから取り出したデータは data/generated.js。

(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const LAYER_COLORS = {
    domain: "#f59e0b",
    application: "#a78bfa",
    adapters: "#2dd4bf",
    workflow: "#4ade80",
    entrypoints: "#38c6d9",
    common: "#94a3b8",
  };
  const KIND_COLORS = {
    actor: "#e879a6",
    screen: "#4aa3ff",
    entry: "#38c6d9",
    application: "#a78bfa",
    workflow: "#4ade80",
    adapter: "#2dd4bf",
    files: "#f59e0b",
    external: "#94a3b8",
  };
  const ACTOR_COLORS = { human: "#e879a6", loop: "#4ade80", both: "#f5c84b" };

  function svgElement(tag, attributes, text) {
    const created = document.createElementNS(SVG_NS, tag);
    Object.entries(attributes || {}).forEach(([key, value]) => created.setAttribute(key, value));
    if (text !== undefined) created.textContent = text;
    return created;
  }

  function htmlElement(tag, className, text) {
    const created = document.createElement(tag);
    if (className) created.className = className;
    if (text !== undefined) created.textContent = text;
    return created;
  }

  function newSvg(width, height) {
    const svg = svgElement("svg", {
      width,
      height,
      viewBox: `0 0 ${width} ${height}`,
      class: "diagram-svg",
    });
    svg.appendChild(markers());
    return svg;
  }

  function markers() {
    const defs = svgElement("defs");
    defs.innerHTML = [
      '<marker id="m-open" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10" fill="none" stroke="context-stroke" stroke-width="1.4"/></marker>',
      '<marker id="m-filled" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker>',
      '<marker id="m-triangle" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="12" markerHeight="12" orient="auto-start-reverse"><path d="M0,0 L12,6 L0,12 z" fill="#10141b" stroke="context-stroke" stroke-width="1.2"/></marker>',
      '<marker id="m-diamond" viewBox="0 0 14 10" refX="1" refY="5" markerWidth="13" markerHeight="10" orient="auto-start-reverse"><path d="M1,5 L7,1 L13,5 L7,9 z" fill="context-stroke"/></marker>',
    ].join("");
    return defs;
  }

  // 箱の中心から、もう一方の点の向きに伸ばした線が、箱の縁と交わる点
  function clipToBox(box, towardX, towardY) {
    const centerX = box.x + box.width / 2;
    const centerY = box.y + box.height / 2;
    const dx = towardX - centerX;
    const dy = towardY - centerY;
    if (dx === 0 && dy === 0) return { x: centerX, y: centerY };
    const scaleX = dx === 0 ? Infinity : box.width / 2 / Math.abs(dx);
    const scaleY = dy === 0 ? Infinity : box.height / 2 / Math.abs(dy);
    const scale = Math.min(scaleX, scaleY);
    return { x: centerX + dx * scale, y: centerY + dy * scale };
  }

  function labelOnLine(group, x, y, text, color) {
    if (!text) return;
    const label = svgElement("text", { x, y, class: "edge-label", fill: color || "#c6ccd6" }, text);
    group.appendChild(label);
    // 文字の後ろに背景を敷く（描いたあとに大きさを測る）
    requestAnimationFrame(() => {
      try {
        const bounds = label.getBBox();
        const background = svgElement("rect", {
          x: bounds.x - 4,
          y: bounds.y - 1,
          width: bounds.width + 8,
          height: bounds.height + 2,
          rx: 3,
          class: "edge-label-bg",
        });
        group.insertBefore(background, label);
      } catch (error) {
        // 隠れているタブでは測れない。開いたときに描き直す
      }
    });
  }

  // ---------------------------------------------------------------------------
  // クラス図
  // ---------------------------------------------------------------------------

  const CLASS = { width: 214, step: 246, rowGap: 64, line: 15, header: 40, padding: 8, margin: 24 };

  function layerOf(module) {
    return module.split(".")[1] || "common";
  }

  function classLines(info, spec) {
    const show = spec.show || "both";
    const sections = [];
    if (show === "fields" || show === "both") sections.push(info.fields);
    if (show === "methods" || show === "both") sections.push(info.methods.map((method) => `${method}`));
    const maxLines = spec.maxLines || 10;
    return sections
      .filter((lines) => lines.length)
      .map((lines) => {
        if (lines.length <= maxLines) return lines;
        return [...lines.slice(0, maxLines - 1), `… ほか ${lines.length - maxLines + 1}`];
      });
  }

  function renderClassDiagram(container, diagram, classes, onSelect) {
    const boxes = new Map();
    const rowHeights = [];
    diagram.classes.forEach((spec) => {
      const info = classes[spec.name];
      if (!info) throw new Error(`クラス ${spec.name} が generated.js にありません`);
      const sections = classLines(info, spec);
      const lineCount = sections.reduce((total, lines) => total + lines.length, 0);
      const height = CLASS.header + sections.length * CLASS.padding + lineCount * CLASS.line + (sections.length ? 4 : 0);
      boxes.set(spec.name, { spec, info, sections, height });
      rowHeights[spec.row] = Math.max(rowHeights[spec.row] || 0, height);
    });
    const rowTops = [];
    let top = CLASS.margin;
    for (let row = 0; row < rowHeights.length; row += 1) {
      rowTops[row] = top;
      top += (rowHeights[row] || 0) + CLASS.rowGap;
    }
    const maxColumn = Math.max(...diagram.classes.map((spec) => spec.col));
    const width = CLASS.margin * 2 + maxColumn * CLASS.step + CLASS.width;
    const height = top - CLASS.rowGap + CLASS.margin;
    boxes.forEach((box) => {
      box.x = CLASS.margin + box.spec.col * CLASS.step;
      box.y = rowTops[box.spec.row];
      box.width = CLASS.width;
    });

    const svg = newSvg(width, height);
    const relationLayer = svgElement("g");
    const boxLayer = svgElement("g");
    const labelLayer = svgElement("g");
    svg.appendChild(relationLayer);
    svg.appendChild(boxLayer);
    svg.appendChild(labelLayer);

    diagram.relations.forEach((relation) => {
      const from = boxes.get(relation.from);
      const to = boxes.get(relation.to);
      if (!from || !to) throw new Error(`関係 ${relation.from} → ${relation.to} の箱がありません`);
      const start = clipToBox(from, to.x + to.width / 2, to.y + to.height / 2);
      const end = clipToBox(to, from.x + from.width / 2, from.y + from.height / 2);
      const attributes = {
        x1: start.x,
        y1: start.y,
        x2: end.x,
        y2: end.y,
        class: `relation relation-${relation.type}`,
        "data-from": relation.from,
        "data-to": relation.to,
      };
      if (relation.type === "implements") {
        attributes["marker-end"] = "url(#m-triangle)";
      } else if (relation.type === "extends") {
        attributes["marker-end"] = "url(#m-triangle)";
      } else if (relation.type === "has") {
        attributes["marker-start"] = "url(#m-diamond)";
        attributes["marker-end"] = "url(#m-open)";
      } else {
        attributes["marker-end"] = "url(#m-open)";
      }
      relationLayer.appendChild(svgElement("line", attributes));
      labelOnLine(labelLayer, (start.x + end.x) / 2, (start.y + end.y) / 2 + 4, relation.label);
    });

    boxes.forEach((box, name) => {
      const color = LAYER_COLORS[layerOf(box.info.module)] || "#94a3b8";
      const group = svgElement("g", { class: "class-box", "data-name": name, tabindex: "0" });
      group.appendChild(
        svgElement("rect", {
          x: box.x,
          y: box.y,
          width: box.width,
          height: box.height,
          rx: 6,
          class: box.info.kind === "protocol" ? "class-rect protocol" : "class-rect",
          stroke: color,
        })
      );
      group.appendChild(svgElement("rect", { x: box.x, y: box.y, width: box.width, height: 4, rx: 2, fill: color }));
      const stereotype = box.info.kind === "protocol" ? "«Protocol»" : layerOf(box.info.module);
      group.appendChild(svgElement("text", { x: box.x + box.width / 2, y: box.y + 17, class: "class-stereotype" }, stereotype));
      group.appendChild(svgElement("text", { x: box.x + box.width / 2, y: box.y + 33, class: "class-name" }, name));
      let y = box.y + CLASS.header;
      box.sections.forEach((lines) => {
        group.appendChild(svgElement("line", { x1: box.x, y1: y, x2: box.x + box.width, y2: y, class: "class-divider" }));
        y += CLASS.padding;
        lines.forEach((line) => {
          const text = svgElement("text", { x: box.x + 9, y: y + 11, class: "class-member" }, line);
          group.appendChild(text);
          y += CLASS.line;
        });
      });
      group.addEventListener("click", () => onSelect(name, box.info));
      group.addEventListener("keydown", (event) => {
        if (event.key === "Enter") onSelect(name, box.info);
      });
      boxLayer.appendChild(group);
      // 長い行は箱の幅で切る
      requestAnimationFrame(() => {
        group.querySelectorAll(".class-member").forEach((text) => truncateText(text, box.width - 16));
      });
    });

    container.appendChild(svg);
    return svg;
  }

  function truncateText(text, maxWidth) {
    try {
      if (text.getComputedTextLength() <= maxWidth) return;
      const full = text.textContent;
      text.appendChild(svgElement("title", {}, full));
      let low = 0;
      let high = full.length;
      while (low < high) {
        const middle = Math.ceil((low + high) / 2);
        text.firstChild.textContent = `${full.slice(0, middle)}…`;
        if (text.getComputedTextLength() <= maxWidth) low = middle;
        else high = middle - 1;
      }
      text.firstChild.textContent = `${full.slice(0, low)}…`;
    } catch (error) {
      // 隠れているタブでは測れない
    }
  }

  // ---------------------------------------------------------------------------
  // シーケンス図
  // ---------------------------------------------------------------------------

  const SEQUENCE = { columnWidth: 150, top: 64, row: 44, selfRow: 58, margin: 40, numberX: 18 };

  function renderSequence(container, sequence, explainTarget) {
    const columnX = new Map();
    sequence.participants.forEach((participant, index) => {
      columnX.set(participant.id, SEQUENCE.margin + 30 + index * SEQUENCE.columnWidth + SEQUENCE.columnWidth / 2);
    });
    const rowY = [];
    let y = SEQUENCE.top + 30;
    sequence.messages.forEach((message) => {
      rowY.push(y);
      y += message.from === message.to ? SEQUENCE.selfRow : SEQUENCE.row;
    });
    const height = y + 20;
    const width = SEQUENCE.margin * 2 + 30 + sequence.participants.length * SEQUENCE.columnWidth;
    const svg = newSvg(width, height);

    const frameLayer = svgElement("g");
    svg.appendChild(frameLayer);
    (sequence.frames || []).forEach((frame) => {
      const startY = rowY[frame.from] - 26;
      const last = sequence.messages[frame.to];
      const endY = rowY[frame.to] + (last.from === last.to ? SEQUENCE.selfRow - 18 : 14);
      frameLayer.appendChild(
        svgElement("rect", {
          x: SEQUENCE.margin + 4,
          y: startY,
          width: width - SEQUENCE.margin * 2 - 8,
          height: endY - startY,
          rx: 4,
          class: `seq-frame seq-frame-${frame.type}`,
        })
      );
      const tag = `${frame.type}　${frame.label}`;
      frameLayer.appendChild(svgElement("text", { x: SEQUENCE.margin + 12, y: startY + 14, class: "seq-frame-label" }, tag));
    });

    sequence.participants.forEach((participant) => {
      const x = columnX.get(participant.id);
      const color = KIND_COLORS[participant.kind] || "#94a3b8";
      svg.appendChild(svgElement("line", { x1: x, y1: SEQUENCE.top, x2: x, y2: height - 10, class: "lifeline" }));
      const boxWidth = SEQUENCE.columnWidth - 18;
      svg.appendChild(
        svgElement("rect", {
          x: x - boxWidth / 2,
          y: 12,
          width: boxWidth,
          height: SEQUENCE.top - 22,
          rx: 6,
          class: "participant",
          stroke: color,
        })
      );
      svg.appendChild(svgElement("rect", { x: x - boxWidth / 2, y: 12, width: 3, height: SEQUENCE.top - 22, fill: color }));
      svg.appendChild(svgElement("text", { x, y: 12 + (SEQUENCE.top - 22) / 2 + 4, class: "participant-label" }, participant.label));
    });

    const messageGroups = [];
    sequence.messages.forEach((message, index) => {
      const group = svgElement("g", { class: "seq-message", "data-index": index });
      const y = rowY[index];
      const fromX = columnX.get(message.from);
      const toX = columnX.get(message.to);
      if (fromX === undefined || toX === undefined) throw new Error(`参加者がありません：${message.from} → ${message.to}`);
      const kind = message.kind || (message.from === message.to ? "self" : "call");
      if (kind === "self") {
        const loopWidth = 34;
        group.appendChild(
          svgElement("path", {
            d: `M${fromX},${y} h${loopWidth} v${SEQUENCE.selfRow - 30} h${-loopWidth + 4}`,
            class: "seq-arrow",
            "marker-end": "url(#m-filled)",
          })
        );
        group.appendChild(svgElement("text", { x: fromX + loopWidth + 6, y: y + 12, class: "seq-text", "text-anchor": "start" }, message.text));
      } else {
        group.appendChild(
          svgElement("line", {
            x1: fromX,
            y1: y,
            x2: toX + (toX > fromX ? -2 : 2),
            y2: y,
            class: `seq-arrow seq-${kind}`,
            "marker-end": kind === "call" ? "url(#m-filled)" : "url(#m-open)",
          })
        );
        group.appendChild(svgElement("text", { x: (fromX + toX) / 2, y: y - 7, class: "seq-text" }, message.text));
      }
      group.appendChild(svgElement("circle", { cx: SEQUENCE.numberX + 10, cy: y, r: 10, class: "seq-number-bg" }));
      group.appendChild(svgElement("text", { x: SEQUENCE.numberX + 10, y: y + 4, class: "seq-number" }, String(index + 1)));
      group.addEventListener("click", () => controller.show(index));
      svg.appendChild(group);
      messageGroups.push(group);
    });

    container.appendChild(svg);

    const controller = {
      current: null,
      show(index) {
        this.current = index;
        svg.classList.toggle("stepping", index !== null);
        messageGroups.forEach((group, groupIndex) => group.classList.toggle("active", groupIndex === index));
        explainTarget.innerHTML = "";
        if (index === null) {
          explainTarget.appendChild(htmlElement("p", "hint", "番号か矢印を押すか、「次へ」で 1 つずつ見ます（← → キーでも動きます）。"));
          return;
        }
        const message = sequence.messages[index];
        const names = new Map(sequence.participants.map((participant) => [participant.id, participant.label]));
        explainTarget.appendChild(htmlElement("div", "explain-route", `${index + 1}.　${names.get(message.from)} → ${names.get(message.to)}`));
        explainTarget.appendChild(htmlElement("div", "explain-title", message.text));
        if (message.explain) explainTarget.appendChild(htmlElement("p", "", message.explain));
      },
      next() {
        const total = sequence.messages.length;
        this.show(this.current === null ? 0 : Math.min(total - 1, this.current + 1));
      },
      previous() {
        this.show(this.current === null ? 0 : Math.max(0, this.current - 1));
      },
    };
    controller.show(null);
    return controller;
  }

  // ---------------------------------------------------------------------------
  // 状態遷移図
  // ---------------------------------------------------------------------------

  const STATE = { width: 170, height: 56 };

  function renderStateDiagram(container, diagram) {
    const svg = newSvg(diagram.width, diagram.height);
    const boxes = new Map(
      diagram.states.map((state) => [state.id, { ...state, width: STATE.width, height: STATE.height }])
    );
    const edgeLayer = svgElement("g");
    const boxLayer = svgElement("g");
    const labelLayer = svgElement("g");
    svg.appendChild(edgeLayer);
    svg.appendChild(boxLayer);
    svg.appendChild(labelLayer);

    const entries = diagram.starts || [{ to: diagram.start, label: "" }];
    entries.forEach((entry, index) => {
      const box = boxes.get(entry.to);
      const dotX = box.x - 34;
      const dotY = box.y + box.height / 2 + (entries.length > 1 ? (index === 0 ? -14 : 14) : 0);
      const target = box.id === diagram.start && entries.length > 1 && index === 0 ? box : box;
      edgeLayer.appendChild(svgElement("circle", { cx: dotX, cy: dotY, r: 6, class: "state-start" }));
      edgeLayer.appendChild(
        svgElement("line", { x1: dotX + 6, y1: dotY, x2: target.x - 2, y2: dotY, class: "state-edge", stroke: "#8a93a3", "marker-end": "url(#m-filled)" })
      );
      if (entry.label) labelOnLine(labelLayer, dotX - 4, dotY - 10, entry.label, "#8a93a3");
    });

    diagram.transitions.forEach((transition) => {
      const from = boxes.get(transition.from);
      const to = boxes.get(transition.to);
      if (!from || !to) throw new Error(`状態がありません：${transition.from} → ${transition.to}`);
      const color = ACTOR_COLORS[transition.actor] || "#c6ccd6";
      if (from === to) {
        const left = from.x + from.width * 0.3;
        const right = from.x + from.width * 0.7;
        const topY = from.y;
        edgeLayer.appendChild(
          svgElement("path", {
            d: `M${left},${topY} C${left - 10},${topY - 54} ${right + 10},${topY - 54} ${right},${topY - 2}`,
            class: "state-edge",
            stroke: color,
            "marker-end": "url(#m-filled)",
          })
        );
        labelOnLine(labelLayer, from.x + from.width / 2, topY - 46, transition.label, color);
        return;
      }
      const fromCenter = { x: from.x + from.width / 2, y: from.y + from.height / 2 };
      const toCenter = { x: to.x + to.width / 2, y: to.y + to.height / 2 };
      const middle = { x: (fromCenter.x + toCenter.x) / 2, y: (fromCenter.y + toCenter.y) / 2 };
      const length = Math.hypot(toCenter.x - fromCenter.x, toCenter.y - fromCenter.y) || 1;
      const normal = { x: -(toCenter.y - fromCenter.y) / length, y: (toCenter.x - fromCenter.x) / length };
      const curve = transition.curve || 0;
      const control = { x: middle.x + normal.x * curve * 2, y: middle.y + normal.y * curve * 2 };
      const start = clipToBox(from, control.x, control.y);
      const end = clipToBox(to, control.x, control.y);
      edgeLayer.appendChild(
        svgElement("path", {
          d: `M${start.x},${start.y} Q${control.x},${control.y} ${end.x},${end.y}`,
          class: "state-edge",
          stroke: color,
          "marker-end": "url(#m-filled)",
        })
      );
      const labelX = 0.25 * start.x + 0.5 * control.x + 0.25 * end.x;
      const labelY = 0.25 * start.y + 0.5 * control.y + 0.25 * end.y;
      labelOnLine(labelLayer, labelX, labelY + (transition.curve ? 4 : -8), transition.label, color);
    });

    boxes.forEach((box) => {
      boxLayer.appendChild(svgElement("rect", { x: box.x, y: box.y, width: box.width, height: box.height, rx: 28, class: "state-box" }));
      boxLayer.appendChild(svgElement("text", { x: box.x + box.width / 2, y: box.y + 24, class: "state-name" }, box.label));
      boxLayer.appendChild(svgElement("text", { x: box.x + box.width / 2, y: box.y + 42, class: "state-sub" }, box.sub || ""));
    });

    container.appendChild(svg);
  }

  // ---------------------------------------------------------------------------
  // フェーズのグラフ（generated.js から）
  // ---------------------------------------------------------------------------

  const GRAPH = { width: 168, height: 46, columnStep: 196, rowStep: 96, margin: 60 };

  function layerGraph(graph) {
    const outgoing = new Map(graph.nodes.map((node) => [node.id, []]));
    graph.edges.forEach((edge) => outgoing.get(edge.source).push(edge));
    // 深さ優先で戻りのエッジ（祖先へ）を見つける
    const backEdges = new Set();
    const state = new Map();
    function visit(id) {
      state.set(id, "open");
      outgoing.get(id).forEach((edge) => {
        const targetState = state.get(edge.target);
        if (targetState === "open") backEdges.add(edge);
        else if (!targetState) visit(edge.target);
      });
      state.set(id, "done");
    }
    visit(graph.entry);
    graph.nodes.forEach((node) => {
      if (!state.has(node.id)) visit(node.id);
    });
    // 戻りのエッジを除いた最長路で段を決める
    const rank = new Map([[graph.entry, 0]]);
    let changed = true;
    let guard = 0;
    while (changed && guard < 200) {
      changed = false;
      guard += 1;
      graph.edges.forEach((edge) => {
        if (backEdges.has(edge) || !rank.has(edge.source)) return;
        const candidate = rank.get(edge.source) + 1;
        if (!rank.has(edge.target) || rank.get(edge.target) < candidate) {
          rank.set(edge.target, candidate);
          changed = true;
        }
      });
    }
    graph.nodes.forEach((node) => {
      if (!rank.has(node.id)) rank.set(node.id, 0);
    });
    const rows = [];
    graph.nodes.forEach((node) => {
      const row = rank.get(node.id);
      (rows[row] = rows[row] || []).push(node.id);
    });
    return { rank, rows, backEdges };
  }

  // エラーの試し直し（*_error・*_give_up と、そこからしか来ない終わり）を外したグラフ
  function withoutErrorHandling(graph) {
    const hidden = new Set(graph.nodes.filter((node) => /(_error|_give_up)$/.test(node.id)).map((node) => node.id));
    let changed = true;
    while (changed) {
      changed = false;
      graph.nodes.forEach((node) => {
        if (hidden.has(node.id) || node.id === graph.entry) return;
        const incoming = graph.edges.filter((edge) => edge.target === node.id && !hidden.has(edge.source));
        if (!incoming.length) {
          hidden.add(node.id);
          changed = true;
        }
      });
    }
    return {
      ...graph,
      nodes: graph.nodes.filter((node) => !hidden.has(node.id)),
      edges: graph.edges.filter((edge) => !hidden.has(edge.source) && !hidden.has(edge.target)),
      hiddenCount: hidden.size,
    };
  }

  function renderPhaseGraph(container, fullGraph, roles, onSelect, showErrors) {
    const graph = showErrors ? fullGraph : withoutErrorHandling(fullGraph);
    const { rows, backEdges } = layerGraph(graph);
    const widest = Math.max(...rows.map((row) => (row ? row.length : 0)));
    const width = GRAPH.margin * 2 + widest * GRAPH.columnStep + 260;
    const height = GRAPH.margin * 2 + rows.length * GRAPH.rowStep;
    const positions = new Map();
    rows.forEach((row, rowIndex) => {
      if (!row) return;
      const rowWidth = row.length * GRAPH.columnStep - (GRAPH.columnStep - GRAPH.width);
      const startX = GRAPH.margin + (widest * GRAPH.columnStep - (GRAPH.columnStep - GRAPH.width) - rowWidth) / 2;
      row.forEach((id, index) => {
        positions.set(id, {
          x: startX + index * GRAPH.columnStep,
          y: GRAPH.margin + rowIndex * GRAPH.rowStep,
          width: GRAPH.width,
          height: GRAPH.height,
        });
      });
    });
    const svg = newSvg(width, height);
    const edgeLayer = svgElement("g");
    const nodeLayer = svgElement("g");
    const labelLayer = svgElement("g");
    svg.appendChild(edgeLayer);
    svg.appendChild(nodeLayer);
    svg.appendChild(labelLayer);
    const rightLane = GRAPH.margin + widest * GRAPH.columnStep;
    const leftLane = 14;
    // 同じ 2 つのノードを結ぶエッジは 1 本にまとめ、札を並べる
    const merged = new Map();
    graph.edges.forEach((edge) => {
      const key = `${edge.source}->${edge.target}`;
      const outcome = edge.on === "*" ? "それ以外" : edge.on;
      const text = `${outcome}${edge.when ? `（${edge.when}）` : ""}${edge.label ? `：${edge.label}` : ""}`;
      if (merged.has(key)) merged.get(key).texts.push(text);
      else merged.set(key, { edge, texts: [text] });
    });
    // 角を丸めた折れ線
    function polyline(points) {
      let d = `M${points[0][0]},${points[0][1]}`;
      for (let index = 1; index < points.length; index += 1) {
        d += ` L${points[index][0]},${points[index][1]}`;
      }
      return d;
    }
    let laneIndex = 0;
    merged.forEach(({ edge, texts }) => {
      const from = positions.get(edge.source);
      const to = positions.get(edge.target);
      const text = texts.join(" / ");
      const rowsApart = Math.round((to.y - from.y) / GRAPH.rowStep);
      if (backEdges.has(edge) || rowsApart <= 0) {
        // 戻り：下の隙間 → 右の通り道 → 上の隙間 → 目当ての上から入る
        laneIndex += 1;
        const shift = (laneIndex % 5) * 4;
        const laneX = rightLane + 16 + (laneIndex % 8) * 14;
        const startX = from.x + from.width - 16 - shift;
        const belowY = from.y + from.height + 10 + shift;
        const endX = to.x + to.width - 16 - shift;
        const aboveY = to.y - 10 - shift;
        edgeLayer.appendChild(
          svgElement("path", {
            d: polyline([[startX, from.y + from.height], [startX, belowY], [laneX, belowY], [laneX, aboveY], [endX, aboveY], [endX, to.y - 2]]),
            class: "graph-edge back",
            "marker-end": "url(#m-filled)",
          })
        );
        labelOnLine(labelLayer, laneX + 4, (belowY + aboveY) / 2, text, "#c9a646");
        return;
      }
      if (rowsApart > 1) {
        // 段を飛ばす：間のノードを避けて左の通り道を通る
        laneIndex += 1;
        const shift = (laneIndex % 5) * 4;
        const laneX = leftLane + (laneIndex % 4) * 6;
        const startX = from.x + 16 + shift;
        const belowY = from.y + from.height + 10 + shift;
        const endX = to.x + 16 + shift;
        const aboveY = to.y - 10 - shift;
        edgeLayer.appendChild(
          svgElement("path", {
            d: polyline([[startX, from.y + from.height], [startX, belowY], [laneX, belowY], [laneX, aboveY], [endX, aboveY], [endX, to.y - 2]]),
            class: "graph-edge skip",
            "marker-end": "url(#m-filled)",
          })
        );
        labelOnLine(labelLayer, endX + 44, aboveY - 4, text);
        return;
      }
      const startX = from.x + from.width / 2;
      const startY = from.y + from.height;
      const endX = to.x + to.width / 2;
      const endY = to.y;
      const middleY = (startY + endY) / 2;
      edgeLayer.appendChild(
        svgElement("path", {
          d: `M${startX},${startY} C${startX},${middleY} ${endX},${middleY} ${endX},${endY - 2}`,
          class: "graph-edge",
          "marker-end": "url(#m-filled)",
        })
      );
      labelOnLine(labelLayer, startX * 0.35 + endX * 0.65, middleY + 4, text);
    });
    const roleByName = new Map(roles.map((role) => [role.name, role]));
    graph.nodes.forEach((node) => {
      const position = positions.get(node.id);
      const group = svgElement("g", { class: `graph-node kind-${node.kind}`, tabindex: "0" });
      group.appendChild(
        svgElement("rect", {
          x: position.x,
          y: position.y,
          width: position.width,
          height: position.height,
          rx: node.kind === "end" ? 23 : 6,
        })
      );
      group.appendChild(svgElement("text", { x: position.x + position.width / 2, y: position.y + 19, class: "graph-node-label" }, node.label || node.id));
      const sub = node.kind === "agent" ? `エージェント・${node.role}` : node.kind === "subgraph" ? `子グラフ・${node.subgraph}` : node.kind === "end" ? "終わり" : node.id;
      group.appendChild(svgElement("text", { x: position.x + position.width / 2, y: position.y + 35, class: "graph-node-sub" }, sub));
      group.addEventListener("click", () => onSelect(node, roleByName.get(node.role)));
      nodeLayer.appendChild(group);
      requestAnimationFrame(() => {
        group.querySelectorAll("text").forEach((text) => truncateText(text, position.width - 12));
      });
    });
    container.appendChild(svg);
    return graph;
  }

  window.TC_DIAGRAMS = {
    renderClassDiagram,
    renderSequence,
    renderStateDiagram,
    renderPhaseGraph,
    htmlElement,
    LAYER_COLORS,
    ACTOR_COLORS,
  };
})();
