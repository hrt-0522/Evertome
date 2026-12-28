// 動く図の表示。コマは組み立てのときに計算し終えている。ここでは選んだコマを描くだけで、手順も式も持たない。
(() => {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let arrows = 0;

  function el(parent, tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    parent.append(node);
    return node;
  }
  function svg(parent, tag, attributes = {}, text) {
    const node = document.createElementNS(NS, tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    if (text !== undefined) node.textContent = text;
    parent.append(node);
    return node;
  }
  const format = n => Number(n.toPrecision(4)).toLocaleString("en-US", {maximumFractionDigits: 6});

  // 前のコマと同じものは、同じ要素を動かす。入れ替えや付け替えが目で追える。
  function items(root, wanted, draw) {
    const old = new Map(Array.from(root.children, node => [node.dataset.key, node]));
    for (const item of wanted) {
      let node = old.get(item.key);
      old.delete(item.key);
      if (!node) {
        node = svg(root, "g", {"data-key": item.key});
        draw(node, item);
      }
      // 置き直すと動きが途切れるので、順番は変えない
      node.setAttribute("class", "item " + (item.role || ""));
      node.style.transform = `translate(${item.x}px, ${item.y}px)`;
    }
    for (const node of old.values()) node.remove();
  }
  function canvas(area, box, name) {
    let picture = area.querySelector("svg");
    if (!picture) {
      picture = svg(area, "svg", {role: "img"});
      svg(picture, "g", {class: "back"});
      svg(picture, "g", {class: "front"});
      svg(picture, "g", {class: "over"});
    }
    picture.setAttribute("viewBox", box.join(" "));
    picture.setAttribute("aria-label", name);
    // 小さい図は等倍、大きい図は文字が読める大きさまで縮め、それより狭ければ横に送る。全体を見るかは読者が選ぶ
    const readable = Math.round(box[2] * 0.92), whole = area.previousElementSibling;
    whole.hidden = readable <= area.clientWidth;
    picture.style.width = area.dataset.whole ? `min(${box[2]}px, 100%)` : `min(${box[2]}px, max(100%, ${readable}px))`;
    return Array.from(picture.children);
  }

  // 横に送る図では、いま見る所（なければ名札の所）を見える位置に置く
  function follow(area, box, spans) {
    const room = area.clientWidth, scale = area.scrollWidth / box[2];
    if (!spans.length || area.scrollWidth <= room + 1) return;
    const left = (Math.min(...spans.map(s => s[0])) - box[0]) * scale - 12;
    const right = (Math.max(...spans.map(s => s[1])) - box[0]) * scale + 12;
    if (left >= area.scrollLeft && right <= area.scrollLeft + room) return;
    area.scrollLeft = right - left > room ? left : (left + right - room) / 2;
  }

  // 注目する所。印の強い順に、最初に見つかった印の場所を返す
  function focus(places, role) {
    for (const wanted of ["now", "new", "compare"]) {
      const found = places.filter(place => role(place) === wanted);
      if (found.length) return found;
    }
    return [];
  }

  function row(area, view) {
    const w = view.cell, n = view.items.length, high = view.bars ? 120 : 0;
    const pointers = new Map();
    for (const [name, place] of view.at) pointers.set(place, [...(pointers.get(place) || []), name]);
    const outside = view.at.some(([, i]) => i < 0 || i >= n) ? w : 0;
    const under = view.numbers ? 46 : 28;
    const box = [-outside - 26, -10, n * w + 2 * outside + 52, high + under + 24 + view.tags * 18];
    const [back, front, over] = canvas(area, box,
      `${view.label}：${view.items.join("、") || "空"}`);
    const seen = new Map();
    const role = i => view.mark[i];
    items(front, view.items.map((text, i) => {
      const count = seen.get(text) || 0;
      seen.set(text, count + 1);
      const tall = view.bars ? Math.max(2, high * view.bars[i] / view.top) : 0;
      return {key: `${text}#${count}`, text, tall, role: role(i), x: i * w, y: 0};
    }), (node, item) => {
      if (view.bars) svg(node, "rect", {class: "box", x: 4, y: high - item.tall, width: w - 8, height: item.tall, rx: 3});
      svg(node, "rect", {class: view.bars ? "" : "box", x: 1, y: high + 2, width: w - 2, height: 34, fill: "none"});
      svg(node, "text", {x: w / 2, y: high + 19}, item.text);
    });
    back.replaceChildren();
    over.replaceChildren();
    if (view.numbers) for (let i = 0; i < n; i++) svg(back, "text", {class: "small", x: i * w + w / 2, y: high + under}, i);
    for (const [place, names] of pointers) {
      names.forEach((name, i) => svg(over, "text", {class: "tag", x: place * w + w / 2, y: high + under + 17 + i * 18}, "▲" + name));
    }
    if (!n) svg(over, "text", {class: "small", x: 0, y: high + 19}, "空");
    const marked = focus(Object.keys(view.mark).map(Number), role);
    follow(area, box, (marked.length ? marked : Array.from(pointers.keys())).map(i => [i * w, (i + 1) * w]));
  }

  function net(area, view) {
    const [back, front, over] = canvas(area, view.box, `${view.label}：${view.nodes.map(n => n[1]).join("、")}`);
    back.replaceChildren();
    over.replaceChildren();
    if (view.directed) {
      const id = `stage-arrow-${++arrows}`;
      const marker = svg(back, "marker", {id, viewBox: "0 0 8 8", refX: 8, refY: 4, markerWidth: 8, markerHeight: 8,
        markerUnits: "userSpaceOnUse", orient: "auto"});
      svg(marker, "path", {class: "arrow", d: "M0 0L8 4L0 8z"});
      for (const [d] of view.links) svg(back, "path", {class: "link", d, "marker-end": `url(#${id})`});
    } else for (const [d] of view.links) svg(back, "path", {class: "link", d});
    for (const [, text, x, y] of view.links) if (text) svg(over, "text", {class: "link-text", x, y}, text);
    items(front, view.nodes.map(([key, text, x, y, half, role, tag]) =>
      ({key: `${key}|${text}|${half}`, text, x, y, half, role, tag})), (node, item) => {
      svg(node, "rect", {class: "box", x: -item.half, y: -17, width: 2 * item.half, height: 34, rx: 17});
      svg(node, "text", {x: 0, y: 0}, item.text);
    });
    for (const [, , x, y, , , tag] of view.nodes) if (tag) svg(over, "text", {class: "tag", x, y: y - 28}, tag + "▼");
    const now = focus(view.nodes, node => node[5]);
    follow(area, view.box, (now.length ? now : view.nodes.filter(node => node[6])).map(([, , x, , half]) => [x - half, x + half]));
  }

  function table(area, view) {
    area.replaceChildren();
    const grid = el(area, "table");
    grid.setAttribute("aria-label", view.label);
    if (view.columns.length) {
      const line = el(el(grid, "thead"), "tr");
      if (view.heads.length) el(line, "td");
      for (const text of view.columns) el(line, "th", "", text).scope = "col";
    }
    const body = el(grid, "tbody");
    view.rows.forEach((cells, r) => {
      const line = el(body, "tr");
      if (view.heads.length) el(line, "th", "", view.heads[r]).scope = "row";
      cells.forEach((text, c) => el(line, "td", view.mark[`${r},${c}`] || "", text));
    });
  }

  function ticks(low, high) {
    const rough = (high - low) / 4;
    const size = 10 ** Math.floor(Math.log10(rough));
    const step = [1, 2, 5, 10].map(m => m * size).find(s => s >= rough * 0.999);
    const found = [];
    for (let i = Math.ceil(low / step - 1e-9); i * step <= high + step * 1e-9; i++) found.push(i * step);
    return found;
  }
  function chart(area, view) {
    let [x0, y0, x1, y1] = view.bounds;
    if (x0 === x1) { x0 -= 1; x1 += 1; }
    if (y0 === y1) { y0 -= 1; y1 += 1; }
    const yt = ticks(y0, y1), left = 24 + 8 * Math.max(...yt.map(v => format(v).length)), H = 230;
    // 画面の幅に合わせて描き、文字は縮めない
    const W = Math.max(270, Math.min(520, area.clientWidth || 520));
    const px = x => left + (x - x0) / (x1 - x0) * (W - left - 24);
    const py = y => 28 + (1 - (y - y0) / (y1 - y0)) * (H - 28);
    const [back, front, over] = canvas(area, [0, 0, W, H + 46], `${view.label}のグラフ`);
    back.replaceChildren();
    front.replaceChildren();
    over.replaceChildren();
    for (const v of yt) {
      svg(back, "path", {class: "grid", d: `M${left} ${py(v)}H${W - 24}`});
      svg(back, "text", {class: "small end", x: left - 6, y: py(v)}, format(v));
    }
    for (const v of ticks(x0, x1)) svg(back, "text", {class: "small", x: px(v), y: H + 16}, format(v));
    svg(back, "path", {class: "axis", d: `M${left} ${H}H${W - 24}`});
    if (view.y) svg(back, "text", {class: "small start", x: 4, y: 10}, view.y);
    if (view.x) svg(back, "text", {class: "small end", x: W - 4, y: H + 36}, view.x);
    view.lines.forEach(([, points], i) => {
      svg(front, "path", {class: `line s${i}`, d: "M" + points.map(([x, y]) => `${px(x).toFixed(1)} ${py(y).toFixed(1)}`).join("L")});
      // 点の少ない線は、曲線でなく値を結んだ線だと分かるようにする
      if (points.length <= 12) for (const [x, y] of points) svg(front, "circle", {class: `spot s${i}`, cx: px(x), cy: py(y), r: 3.5});
    });
    const placed = [];
    view.points.forEach(([name, x, y]) => {
      svg(over, "circle", {class: "dot", cx: px(x), cy: py(y), r: 6});
      const right = px(x) > W * 0.6;
      const text = svg(over, "text", {class: "tag link-text " + (right ? "end" : "start"), x: px(x) + (right ? -10 : 10)}, name);
      // 近い点の名札は、上下にずらして重ねない
      const free = [-12, 14, -30, 32, -48, 50, -66].find(shift => {
        text.setAttribute("y", py(y) + shift);
        const b = text.getBBox();
        return b.y > 16 && b.y + b.height < H + 4 && !placed.some(p =>
          b.x < p.x + p.width && p.x < b.x + b.width && b.y < p.y + p.height && p.y < b.y + b.height);
      });
      if (free === undefined) text.setAttribute("y", py(y) - 12);
      placed.push(text.getBBox());
    });
    hover(area, view, px, W);
    let legend = area.querySelector(".stage-legend");
    if (!legend) legend = el(area, "ul", "stage-legend");
    legend.replaceChildren();
    legend.hidden = view.lines.length < 2 && !!view.y;
    view.lines.forEach(([name], i) => {
      const line = el(legend, "li");
      svg(svg(line, "svg", {viewBox: "0 0 24 20", "aria-hidden": "true"}), "path", {class: `line s${i}`, d: "M0 10H24"});
      el(line, "span", "", name);
    });
  }
  // 線の上の近い点の値を、図の下に文字で出す
  function hover(area, view, px, W) {
    let out = area.querySelector(".stage-count");
    if (!out) out = el(area, "div", "stage-count");
    const near = view.lines.some(([, points]) => points.length > 1);
    out.textContent = near ? "図の上を指すと、その場所の値が出ます。" : "";
    const picture = area.querySelector("svg");
    picture.onpointermove = near ? event => {
      const at = (event.clientX - picture.getBoundingClientRect().left) / picture.getBoundingClientRect().width * W;
      out.textContent = view.lines.map(([name, points]) => {
        const p = points.reduce((a, b) => Math.abs(px(b[0]) - at) < Math.abs(px(a[0]) - at) ? b : a);
        return `${name}：${format(p[0])} のとき ${format(p[1])}`;
      }).join("　");
    } : null;
  }
  const draw = {row, net, table, chart};

  function start(root) {
    const data = JSON.parse(root.querySelector('script[type="application/json"]').textContent);
    const live = root.querySelector(".stage-live");
    const chosen = data.controls.map(c => c.start);
    let run, index = 0, timer;

    const panel = el(live, "div", "stage-controls");
    const knobs = data.controls.map((control, i) => {
      const box = el(panel, "label", "", control.label);
      let input, shown;
      if (control.numeric) {
        shown = el(box, "output");
        input = el(box, "input");
        input.type = "range";
        input.min = 0;
        input.max = control.values.length - 1;
        input.step = 1;
      } else {
        input = el(box, "select");
        control.values.forEach((value, v) => { el(input, "option", "", value).value = v; });
      }
      // output も名札の相手になれるので、つまみを名指しする
      input.id = box.htmlFor = `${root.id}-${i}`;
      input.dataset.control = control.name;
      const update = () => {
        const text = control.values[chosen[i]] + control.unit;
        input.value = chosen[i];
        if (shown) {
          shown.value = text;
          input.setAttribute("aria-valuetext", text);
        }
      };
      input.addEventListener("input", () => {
        chosen[i] = Number(input.value);
        select();
      });
      return update;
    });
    if (data.presets.length) {
      const bar = el(live, "div", "stage-presets");
      for (const [name, places] of data.presets) {
        const button = el(bar, "button", "", name);
        button.type = "button";
        button.addEventListener("click", () => {
          chosen.splice(0, chosen.length, ...places);
          select();
        });
      }
    }
    const bar = el(live, "div", "stage-steps");  // 図の高さが変わっても動かないよう、図の上に置く
    const views = el(live, "div");
    const legend = el(live, "ul", "stage-legend");
    for (const [role, meaning] of data.legend) {
      const line = el(legend, "li", role);
      svg(svg(line, "svg", {viewBox: "0 0 24 20", "aria-hidden": "true"}), "rect",
        {class: "box", x: 2, y: 2, width: 20, height: 16, rx: 3});
      el(line, "span", "", meaning);
    }
    legend.hidden = !data.legend.length;
    const values = el(live, "dl", "stage-values");
    const note = el(live, "p", "stage-note");
    note.setAttribute("role", "status");
    const button = (text, label, cls, action) => {
      const node = el(bar, "button", cls, text);
      node.type = "button";
      if (label) node.setAttribute("aria-label", label);
      node.addEventListener("click", action);
      return node;
    };
    const back = button("戻る", "", "stage-back", () => { stop(); show(index - 1); });
    const next = button("進む", "", "stage-next", () => { stop(); show(index + 1); });
    const play = button("再生", "", "stage-play", () => {
      if (timer) { stop(); return; }
      if (index === run.length - 1) show(0);
      play.textContent = "止める";
      note.setAttribute("aria-live", "off");
      timer = setInterval(() => index < run.length - 1 ? show(index + 1) : stop(), 1400);
    });
    const seek = el(bar, "input", "stage-seek");
    seek.type = "range";
    seek.min = 0;
    seek.setAttribute("aria-label", "手順の位置");
    seek.addEventListener("input", () => { stop(); show(Number(seek.value)); });
    const count = el(bar, "span", "stage-count");

    function stop() {
      clearInterval(timer);
      timer = undefined;
      play.textContent = "再生";
      note.removeAttribute("aria-live");
    }
    function paint(frame) {
      const old = new Map(Array.from(views.children, node => [node.dataset.view, node]));
      for (const view of frame.views) {
        const key = view.kind + "|" + view.label;
        let box = old.get(key);
        old.delete(key);
        if (!box) {
          box = el(views, "div", "stage-view");
          box.dataset.view = key;
          el(box, "div", "stage-name", view.label);
          const whole = el(box, "button", "stage-whole", "全体を見る"), area = el(box, "div", "stage-scroll");
          whole.type = "button";
          whole.hidden = true;
          whole.addEventListener("click", () => {
            if (area.dataset.whole) delete area.dataset.whole; else area.dataset.whole = "1";
            whole.textContent = area.dataset.whole ? "大きく見る" : "全体を見る";
            paint(run[index]);
          });
        }
        views.append(box);
        draw[view.kind](box.lastElementChild, view);
      }
      for (const node of old.values()) node.remove();
    }
    function show(i) {
      index = Math.max(0, Math.min(run.length - 1, i));
      const frame = run[index];
      paint(frame);
      values.replaceChildren();
      for (const [name, value] of frame.values) {
        const pair = el(values, "div");
        el(pair, "dt", "", name);
        el(pair, "dd", "", value);
      }
      values.hidden = !frame.values.length;
      note.textContent = frame.note;
      back.disabled = index === 0;
      next.disabled = index === run.length - 1;
      seek.value = index;
      seek.setAttribute("aria-valuetext", `${index + 1} / ${run.length}`);
      count.textContent = `${index + 1} / ${run.length}`;
    }
    function select() {
      stop();
      const place = data.controls.reduce((sum, c, i) => sum * c.values.length + chosen[i], 0);
      run = data.runs[place];
      knobs.forEach(update => update());
      seek.max = run.length - 1;
      bar.hidden = data.runs.every(r => r.length === 1);
      play.disabled = run.length === 1;
      show(0);
      describe();
    }
    // 文章で読む手順も、選んだ値に合わせる
    function describe() {
      const chosenText = data.controls.map((c, i) => `${c.label} ${c.values[chosen[i]]}${c.unit}`).join("、");
      root.querySelector("summary").textContent = "手順を文章で読む" + (chosenText && `（${chosenText}）`);
      const list = root.querySelector("details ol");
      list.replaceChildren();
      for (const frame of run) {
        const rows = frame.views.filter(v => v.kind === "row").map(v => `${v.label}：${v.items.join("、") || "空"}`);
        el(list, "li", "", [frame.note, ...rows, ...frame.values.map(([name, value]) => `${name}：${value}`)].join("　"));
      }
    }
    if (reduced.matches) play.hidden = true;
    root.classList.add("stage-ready");
    select();
    // 画面の向きや幅が変わったら、グラフを描き直す
    let wide = views.clientWidth;
    new ResizeObserver(() => {
      if (views.clientWidth === wide) return;
      wide = views.clientWidth;
      paint(run[index]);
    }).observe(views);
  }
  for (const root of document.querySelectorAll(".stage")) start(root);
})();
