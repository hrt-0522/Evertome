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

  // 文字の幅（描く前に測る。隠れたタブでも測れるよう、canvas を使う）
  const measureContext = document.createElement("canvas").getContext("2d");
  function textWidth(text, font) {
    measureContext.font = font;
    return measureContext.measureText(text).width;
  }

  // 文字を、箱とほかの文字に重ならない最初の候補の位置に置く
  function labelPlacer(boxes) {
    const taken = boxes.map((box) => ({ x: box.x - 4, y: box.y - 4, width: box.width + 8, height: box.height + 8 }));
    function overlaps(rect) {
      return taken.some(
        (other) =>
          rect.x < other.x + other.width && rect.x + rect.width > other.x && rect.y < other.y + other.height && rect.y + rect.height > other.y
      );
    }
    return {
      place(layer, text, color, candidates, anchor = "middle") {
        if (!text) return;
        const width = textWidth(text, "10.5px sans-serif") + 10;
        const height = 16;
        const rectAt = (point) => ({
          x: anchor === "start" ? point.x - 4 : point.x - width / 2,
          y: point.y - 12,
          width,
          height,
        });
        const chosen = candidates.find((point) => !overlaps(rectAt(point))) || candidates[0];
        const rect = rectAt(chosen);
        taken.push(rect);
        layer.appendChild(svgElement("rect", { ...rect, rx: 3, class: "edge-label-bg" }));
        layer.appendChild(
          svgElement("text", { x: rect.x + width / 2, y: rect.y + 12, class: "edge-label", fill: color || "#c6ccd6" }, text)
        );
      },
    };
  }

  // 箱をドラッグで動かす。位置は覚えない（再読み込みで元に戻る）
  function makeDraggable(svg, group, box, onMove) {
    let start = null;
    function toSvg(event) {
      const matrix = svg.getScreenCTM();
      if (!matrix) return { x: event.clientX, y: event.clientY };
      const point = svg.createSVGPoint();
      point.x = event.clientX;
      point.y = event.clientY;
      return point.matrixTransform(matrix.inverse());
    }
    const base = { x: box.x, y: box.y };
    group.classList.add("draggable");
    group.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) return;
      const point = toSvg(event);
      start = { pointerX: point.x, pointerY: point.y, x: box.x, y: box.y, moved: false };
      group.setPointerCapture(event.pointerId);
      group.classList.add("dragging");
    });
    group.addEventListener("pointermove", (event) => {
      if (!start) return;
      const point = toSvg(event);
      const dx = point.x - start.pointerX;
      const dy = point.y - start.pointerY;
      if (!start.moved && Math.hypot(dx, dy) < 3) return;
      start.moved = true;
      box.x = start.x + dx;
      box.y = start.y + dy;
      group.setAttribute("transform", `translate(${box.x - base.x},${box.y - base.y})`);
      onMove();
    });
    function finish(event) {
      if (!start) return;
      if (start.moved) group.dataset.dragged = "1";
      start = null;
      group.classList.remove("dragging");
      if (group.hasPointerCapture(event.pointerId)) group.releasePointerCapture(event.pointerId);
    }
    group.addEventListener("pointerup", finish);
    group.addEventListener("pointercancel", finish);
    // ドラッグのあとのクリックは、選んだことにしない
    group.addEventListener(
      "click",
      (event) => {
        if (group.dataset.dragged) {
          delete group.dataset.dragged;
          event.stopImmediatePropagation();
        }
      },
      true
    );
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

    function drawRelations() {
    relationLayer.innerHTML = "";
    labelLayer.innerHTML = "";
    const placer = labelPlacer([...boxes.values()]);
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
      const candidates = [0.5, 0.4, 0.6, 0.3, 0.7].flatMap((ratio) => {
        const x = start.x + (end.x - start.x) * ratio;
        const y = start.y + (end.y - start.y) * ratio + 4;
        return [{ x, y }, { x: x + 40, y }, { x: x - 40, y }];
      });
      placer.place(labelLayer, relation.label, "#c6ccd6", candidates);
    });
    }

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
      makeDraggable(svg, group, box, drawRelations);
      // 長い行は箱の幅で切る
      requestAnimationFrame(() => {
        group.querySelectorAll(".class-member").forEach((text) => truncateText(text, box.width - 16));
      });
    });

    drawRelations();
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

  // frameHeader：枠（opt・loop など）の名前を書く帯の高さ。枠が始まる行の上に、この分だけ間を空けて、
  // 名前が最初のメッセージの文字に重ならないようにする
  const SEQUENCE = { columnWidth: 150, top: 64, row: 44, selfRow: 58, margin: 40, numberX: 18, frameHeader: 22 };

  function renderSequence(container, sequence, explainTarget) {
    const columnX = new Map();
    sequence.participants.forEach((participant, index) => {
      columnX.set(participant.id, SEQUENCE.margin + 30 + index * SEQUENCE.columnWidth + SEQUENCE.columnWidth / 2);
    });
    // 同じ行から始まる枠は、外側（長い枠）ほど上に置く。depth は内側から数えた段
    const frames = (sequence.frames || []).map((frame) => ({ ...frame }));
    const startingAt = new Map();
    frames.forEach((frame) => {
      const list = startingAt.get(frame.from) || [];
      list.push(frame);
      startingAt.set(frame.from, list);
    });
    startingAt.forEach((list) => {
      list.sort((first, second) => first.to - second.to);
      list.forEach((frame, depth) => (frame.depth = depth));
    });
    const rowY = [];
    let y = SEQUENCE.top + 30;
    sequence.messages.forEach((message, index) => {
      y += (startingAt.get(index) || []).length * SEQUENCE.frameHeader;
      rowY.push(y);
      y += message.from === message.to ? SEQUENCE.selfRow : SEQUENCE.row;
    });
    const height = y + 20;
    const width = SEQUENCE.margin * 2 + 30 + sequence.participants.length * SEQUENCE.columnWidth;
    const svg = newSvg(width, height);

    const frameLayer = svgElement("g");
    svg.appendChild(frameLayer);
    frames.forEach((frame) => {
      const startY = rowY[frame.from] - 26 - (frame.depth + 1) * SEQUENCE.frameHeader;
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

  const STATE = { minWidth: 160, height: 58, margin: 40, labelFont: "11px sans-serif" };

  function quadraticPoint(start, control, end, t) {
    const u = 1 - t;
    return {
      x: u * u * start.x + 2 * u * t * control.x + t * t * end.x,
      y: u * u * start.y + 2 * u * t * control.y + t * t * end.y,
    };
  }

  function renderStateDiagram(container, diagram) {
    const boxes = new Map(
      diagram.states.map((state) => {
        const width = Math.max(
          STATE.minWidth,
          textWidth(state.label, "700 13px monospace") + 40,
          textWidth(state.sub || "", "11px sans-serif") + 30
        );
        return [state.id, { ...state, width, height: STATE.height }];
      })
    );
    const pairs = new Set(diagram.transitions.map((transition) => `${transition.from}>${transition.to}`));
    // 左上をそろえる（上と左には、弧・自分に戻る線・入口の印の余白を取る）
    const minX = Math.min(...[...boxes.values()].map((box) => box.x));
    const minY = Math.min(...[...boxes.values()].map((box) => box.y));
    boxes.forEach((box) => {
      box.x -= minX;
      box.y -= minY;
    });
    const extent = () => {
      let right = 0;
      let bottom = 0;
      boxes.forEach((box) => {
        right = Math.max(right, box.x + box.width);
        bottom = Math.max(bottom, box.y + box.height);
      });
      return { right, bottom };
    };
    const { right, bottom } = extent();
    const width = right + STATE.margin * 2 + 140 + 200;
    const height = bottom + STATE.margin * 2 + 70 + 90;
    const svg = newSvg(width, height);
    // 枠の幅いっぱいに描く（縦横の比は保つ）
    svg.setAttribute("width", "100%");
    svg.removeAttribute("height");
    svg.style.maxHeight = "calc(100vh - 260px)";
    svg.style.minHeight = "420px";
    const offset = { x: STATE.margin + 140, y: STATE.margin + 70 };
    boxes.forEach((box) => {
      box.x += offset.x;
      box.y += offset.y;
    });
    const edgeLayer = svgElement("g");
    const boxLayer = svgElement("g");
    const labelLayer = svgElement("g");
    svg.appendChild(edgeLayer);
    svg.appendChild(boxLayer);
    svg.appendChild(labelLayer);

    function drawEdges() {
      edgeLayer.innerHTML = "";
      labelLayer.innerHTML = "";
      const placer = labelPlacer([...boxes.values()]);
      const entries = diagram.starts || [{ to: diagram.start, label: "" }];
      entries.forEach((entry) => {
        const box = boxes.get(entry.to);
        const dotX = box.x - 36;
        const dotY = box.y + box.height / 2;
        edgeLayer.appendChild(svgElement("circle", { cx: dotX, cy: dotY, r: 6, class: "state-start" }));
        edgeLayer.appendChild(
          svgElement("line", { x1: dotX + 6, y1: dotY, x2: box.x - 2, y2: dotY, class: "state-edge", stroke: "#8a93a3", "marker-end": "url(#m-filled)" })
        );
        const labelWidth = textWidth(entry.label || "", "10.5px sans-serif");
        if (entry.label) {
          placer.place(labelLayer, entry.label, "#8a93a3", [
            { x: dotX - labelWidth / 2 - 14, y: dotY + 4 },
            { x: dotX - labelWidth / 2 + 20, y: dotY - 18 },
            { x: dotX - labelWidth / 2 + 20, y: dotY + 26 },
          ]);
        }
      });

      diagram.transitions.forEach((transition) => {
        const from = boxes.get(transition.from);
        const to = boxes.get(transition.to);
        const color = ACTOR_COLORS[transition.actor] || "#c6ccd6";
        if (from === to) {
          const side = transition.loop || "top";
          let d;
          let anchor;
          if (side === "right") {
            const x = from.x + from.width;
            const top = from.y + from.height * 0.25;
            const lower = from.y + from.height * 0.75;
            d = `M${x},${top} C${x + 70},${top - 24} ${x + 70},${lower + 24} ${x + 2},${lower}`;
            anchor = { x: x + 62, y: from.y + from.height / 2 };
          } else {
            const sign = side === "bottom" ? 1 : -1;
            const edgeY = side === "bottom" ? from.y + from.height : from.y;
            const left = from.x + from.width * 0.3;
            const rightX = from.x + from.width * 0.7;
            d = `M${left},${edgeY} C${left - 10},${edgeY + sign * 60} ${rightX + 10},${edgeY + sign * 60} ${rightX},${edgeY + sign * 2}`;
            anchor = { x: from.x + from.width / 2, y: edgeY + sign * 54 };
          }
          edgeLayer.appendChild(svgElement("path", { d, class: "state-edge", stroke: color, "marker-end": "url(#m-filled)" }));
          const shift = side === "right" ? { x: 8, y: 0 } : { x: 0, y: side === "bottom" ? 12 : -12 };
          placer.place(labelLayer, transition.label, color, [
            { x: anchor.x + shift.x + (side === "right" ? 0 : 0), y: anchor.y + shift.y },
            { x: anchor.x + shift.x * 2, y: anchor.y + shift.y * 2 },
          ], side === "right" ? "start" : "middle");
          return;
        }
        const fromCenter = { x: from.x + from.width / 2, y: from.y + from.height / 2 };
        const toCenter = { x: to.x + to.width / 2, y: to.y + to.height / 2 };
        const middle = { x: (fromCenter.x + toCenter.x) / 2, y: (fromCenter.y + toCenter.y) / 2 };
        const length = Math.hypot(toCenter.x - fromCenter.x, toCenter.y - fromCenter.y) || 1;
        const normal = { x: -(toCenter.y - fromCenter.y) / length, y: (toCenter.x - fromCenter.x) / length };
        // 反対向きの線があれば、何も書いていなくても左右に分ける
        const reverse = pairs.has(`${transition.to}>${transition.from}`);
        const curve = transition.curve !== undefined ? transition.curve : reverse ? 22 : 0;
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
        // 線に沿って、ほかの文字と箱に重ならない場所を探す（反対向きの線とは外側に分ける）
        const side = curve >= 0 ? 1 : -1;
        const candidates = [];
        [0.5, 0.4, 0.6, 0.3, 0.7, 0.25, 0.75].forEach((t) => {
          const point = quadraticPoint(start, control, end, t);
          [0, 14, 28, 42].forEach((push) => {
            candidates.push({ x: point.x + normal.x * push * side, y: point.y + normal.y * push * side + 4 });
          });
        });
        placer.place(labelLayer, transition.label, color, candidates);
      });
    }

    function drawBoxes() {
      boxLayer.innerHTML = "";
      boxes.forEach((box) => {
        const group = svgElement("g", { class: "state-node draggable" });
        group.appendChild(svgElement("rect", { x: box.x, y: box.y, width: box.width, height: box.height, rx: 29, class: "state-box" }));
        group.appendChild(svgElement("text", { x: box.x + box.width / 2, y: box.y + 24, class: "state-name" }, box.label));
        group.appendChild(svgElement("text", { x: box.x + box.width / 2, y: box.y + 43, class: "state-sub" }, box.sub || ""));
        boxLayer.appendChild(group);
        makeDraggable(svg, group, box, drawEdges);
      });
    }

    drawBoxes();
    drawEdges();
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
    function drawEdges() {
    edgeLayer.innerHTML = "";
    labelLayer.innerHTML = "";
    const placer = labelPlacer([...positions.values()]);
    let rightLane = 0;
    positions.forEach((position) => {
      rightLane = Math.max(rightLane, position.x + position.width);
    });
    rightLane += 10;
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
        placer.place(labelLayer, text, "#c9a646", [0.5, 0.35, 0.65, 0.2, 0.8].map((ratio) => ({ x: laneX + 4, y: belowY + (aboveY - belowY) * ratio })), "start");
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
        placer.place(labelLayer, text, "#c6ccd6", [{ x: endX + 44, y: aboveY - 4 }, { x: endX + 44, y: aboveY + 12 }, { x: endX + 120, y: aboveY - 4 }]);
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
      placer.place(labelLayer, text, "#c6ccd6", [0.65, 0.5, 0.8, 0.35].flatMap((ratio) => [{ x: startX + (endX - startX) * ratio, y: middleY + 4 }, { x: startX + (endX - startX) * ratio, y: middleY + 18 }, { x: startX + (endX - startX) * ratio, y: middleY - 10 }]));
    });
    }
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
      makeDraggable(svg, group, position, drawEdges);
      requestAnimationFrame(() => {
        group.querySelectorAll("text").forEach((text) => truncateText(text, position.width - 12));
      });
    });
    drawEdges();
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
