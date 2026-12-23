(() => {
  "use strict";
  const names = {
    mean: "平均",
    median: "中央値",
    sum: "合計",
    min: "最小値",
    max: "最大値",
    range: "範囲幅",
    count: "個数",
    change: "最後と最初の差",
  };
  const decimal = new Intl.NumberFormat("en-US", {
    useGrouping: false,
    maximumFractionDigits: 6,
  });
  const fmt = (n) => decimal.format(n).replace(/^-0$/, "0");
  function measure(data) {
    const sorted = [...data].sort((a, b) => a - b),
      count = data.length,
      mid = Math.floor(count / 2);
    const min = sorted[0],
      max = sorted[count - 1],
      total = data.reduce((a, b) => a + Math.round(b * 1000), 0);
    const median =
      count % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
    return {
      mean: total / (1000 * count),
      median,
      sum: total / 1000,
      min,
      max,
      range: max - min,
      count,
      change: data.at(-1) - data[0],
    };
  }
  for (const root of document.querySelectorAll("[data-series]")) {
    const p = JSON.parse(root.dataset.series),
      s = p.series;
    const initial = measure(s.data),
      view = document.createElement("div");
    view.innerHTML = `<header><b></b><button type="button">初期値に戻す</button></header>
      <p class="initial"></p><p class="task"></p><div class="choices"></div>
      <div class="prediction" aria-live="polite"></div>
      <details class="practice-work"><summary>数直線と計算を開く</summary>
      <svg role="img"></svg><div class="points"></div>
      <label>選んだ値<input type="range"></label>
      <div class="entry"><label>値を入力 <input type="number"></label>
      <label>追加する値 <input class="new-value" required type="number"></label><button type="button" class="add">値を追加</button>
      <button type="button" class="remove">選択を削除</button></div>
      <output aria-live="polite"></output><label>詳しく見る <select></select></label>
      <p class="reason"></p></details><p class="feedback" aria-live="polite"></p>
      <button class="again" type="button">やり直す</button>
      <button class="transfer" type="button">別の条件へ</button>`;
    // 初期図と同じ凡例・印を再利用し、操作時は位置と数値だけを更新する。
    const plot = root.querySelector(".line-plot");
    if (!plot) continue;
    const box = plot.querySelector("details");
    if (box) box.replaceWith(box.querySelector(".line-key"));
    view.querySelector("svg").replaceWith(plot);
    const el = (q) => view.querySelector(q),
      line = el("svg"),
      range = el("[type=range]"),
      field = el("[type=number]"),
      select = el("select");
    let data, selected, trial, drag, answered;
    el("b").textContent = s.label + "（" + s.unit + "）";
    el(".initial").textContent = "初期値　" + s.data.map(fmt).join("、");
    const work = el(".practice-work");
    const extra = el(".new-value");
    for (const input of [field, range, extra])
      Object.assign(input, { min: s.low, max: s.high, step: s.step });
    for (const key of s.metrics) select.add(new Option(names[key], key));
    function button(parent, text, action) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = text;
      b.onclick = action;
      parent.append(b);
      return b;
    }
    const pos = (n) => 16 + (288 * (n - s.low)) / (s.high - s.low);
    function draw() {
      const m = measure(data),
        key = select.value,
        rows = [];
      let dots = "";
      data.forEach((n, i) => {
        const x = pos(n);
        let row = rows.findIndex((xs) => xs.every((a) => Math.abs(a - x) > 16));
        if (row < 0) {
          row = rows.length;
          rows.push([]);
        }
        rows[row].push(x);
        dots += `<circle data-index="${i}" cx="${x}" cy="${-13 - 17 * row}" r="6" fill="${i === selected ? "#b34417" : "#17645e"}" stroke="#fff"/>`;
        if (i === selected)
          dots += `<path d="M${x - 5} 4h10l-5 6z" fill="#b34417"/>`;
      });
      const top = 25 + 17 * rows.length;
      line.setAttribute("viewBox", `0 ${-top} 320 ${top + 34}`);
      line.setAttribute(
        "aria-label",
        s.label +
          "の数直線（" +
          s.unit +
          "）。" +
          data.map(fmt).join("、") +
          "。下のボタンとスライダーで変更できます。",
      );
      line.innerHTML = `<path d="M16 0H304M16 -5v10M304 -5v10" stroke="currentColor"/>${dots}
        <text x="5" y="26">${s.low}</text><text x="315" y="26" text-anchor="end">${s.high}</text>`;
      plot.querySelectorAll("[data-mark]").forEach((mark, i) => {
        const k = mark.dataset.mark;
        mark.setAttribute(
          "transform",
          `translate(${pos(m[k])} ${10 + 20 * i})`,
        );
        const label = el('[data-legend="' + k + '"]');
        label.textContent =
          label.textContent.split(" ")[0] +
          " " +
          names[k] +
          " " +
          fmt(m[k]) +
          s.unit;
      });
      const points = el(".points");
      if (points.childElementCount !== data.length) {
        points.replaceChildren();
        data.forEach((n, i) =>
          button(points, "", () => {
            selected = i;
            draw();
          }),
        );
      }
      [...points.children].forEach((b, i) => {
        b.textContent = fmt(data[i]);
        b.setAttribute("aria-label", i + 1 + "番目 " + fmt(data[i]) + s.unit);
        b.setAttribute("aria-pressed", String(i === selected));
      });
      range.value = data[selected];
      if (field !== document.activeElement) field.value = range.value;
      range.setAttribute(
        "aria-label",
        selected + 1 + "番目の値（" + s.unit + "）",
      );
      el(".remove").disabled = data.length <= 2;
      el(".add").disabled = data.length >= 20;
      const out = el("output");
      out.replaceChildren();
      for (const k of s.metrics) {
        const v = document.createElement("span");
        v.dataset.metric = k;
        const diff = m[k] - initial[k];
        v.textContent =
          names[k] +
          " " +
          fmt(m[k]) +
          (k === "count" ? "個" : s.unit) +
          "（初期値との差 " +
          (diff > 0 ? "+" : "") +
          fmt(diff) +
          (k === "count" ? "個" : s.unit) +
          "）";
        out.append(v);
      }
      const sorted = [...data].sort((a, b) => a - b),
        mid = Math.floor(data.length / 2);
      const why = {
        mean: `合計 ${fmt(m.sum)}${s.unit} を ${m.count} 個で割ります。どの値の変化も合計に反映されます。`,
        median:
          "小さい順に並べると（" +
          s.unit +
          "）" +
          sorted.map(fmt).join("、") +
          "。" +
          (m.count % 2
            ? "中央の " + fmt(sorted[mid]) + " を使います。"
            : "中央の " +
              fmt(sorted[mid - 1]) +
              " と " +
              fmt(sorted[mid]) +
              " を足して2で割ります。"),
        sum: "すべての値を足します。値を一つ動かすと、その差だけ合計が変わります。",
        min: "最も小さい値です。他の値がこれより小さくなると入れ替わります。",
        max: "最も大きい値です。他の値がこれより大きくなると入れ替わります。",
        count: "数えた個数です。移動では変わらず、追加や削除で変わります。",
        range: `最大値 ${fmt(m.max)}${s.unit} から最小値 ${fmt(m.min)}${s.unit} を引きます。両端の値だけで決まります。`,
        change: `最後の ${fmt(data.at(-1))}${s.unit} から最初の ${fmt(data[0])}${s.unit} を引きます。途中の値は使いません。`,
      };
      el(".reason").textContent = why[key];
    }
    function ask(index) {
      trial = index;
      answered = false;
      const t = p.trials[index],
        key = s.targets[index],
        v = t.values;
      const unit = key === "count" ? "個" : s.unit;
      const change =
        v.length === 1
          ? fmt(v[0]) + s.unit + " を追加"
          : v[0] + 1 + "番目を " + fmt(v[1]) + s.unit + " に変更";
      el(".task").textContent =
        (trial ? "別の条件　" : "予想する　") +
        t.condition +
        (/[。！？.?!]$/u.test(t.condition) ? "" : "。") +
        "初期状態から " +
        change +
        "。" +
        t.question +
        "（" +
        names[key] +
        "）";
      el(".choices").replaceChildren();
      el(".prediction").textContent =
        "予想を一つ選択 → 変更後の数直線と計算を確認";
      el(".feedback").textContent = "";
      el(".again").hidden = el(".transfer").hidden = true;
      t.options.forEach((opt, i) =>
        button(el(".choices"), opt + unit, () => {
          if (answered) return;
          data = [...s.data];
          if (v.length === 1) {
            data.push(v[0]);
            selected = data.length - 1;
          } else {
            selected = v[0];
            data[selected] = v[1];
          }
          work.open = true;
          select.value = key;
          draw();
          answered = true;
          for (const b of el(".choices").children) b.disabled = true;
          const value = measure(data)[key];
          const first = p.answer_order === "reason-first";
          const working =
            p.answer_order === "ascending-first"
              ? "昇順（" +
                s.unit +
                "）" +
                [...data]
                  .sort((a, b) => a - b)
                  .map(fmt)
                  .join("、") +
                "　"
              : first
                ? t.why + "　"
                : "";
          el(".prediction").textContent =
            working + "試した結果　" + names[key] + " " + fmt(value) + unit;
          el(".feedback").textContent =
            (i === t.correct
              ? "予想どおり。"
              : "予想は " + opt + unit + "。計算結果と比べましょう。") +
            (first ? "" : t.why);
          el(".again").hidden = el(".transfer").hidden = false;
          el(".transfer").textContent = trial ? "最初の条件へ" : "別の条件へ";
        }),
      );
    }
    function reset(index) {
      work.open = false;
      extra.value = s.high;
      data = [...s.data];
      selected = 0;
      select.value = s.metrics[0];
      ask(index);
      draw();
    }
    function update(value) {
      if (answered) ask(trial);
      data[selected] = value;
      draw();
    }
    range.oninput = () => update(range.valueAsNumber);
    field.oninput = () => {
      if (field.value && field.validity.valid) update(field.valueAsNumber);
    };
    field.onchange = () => {
      field.value = data[selected];
    };
    el(".add").onclick = () => {
      if (answered) ask(trial);
      if (!extra.reportValidity()) return;
      data.push(extra.valueAsNumber);
      selected = data.length - 1;
      draw();
      range.focus({ preventScroll: true });
    };
    el(".remove").onclick = () => {
      if (answered) ask(trial);
      data.splice(selected, 1);
      selected = Math.min(selected, data.length - 1);
      draw();
    };
    select.onchange = draw;
    el("header button").onclick = () => reset(0);
    el(".again").onclick = () => reset(trial);
    el(".transfer").onclick = () => reset(1 - trial);
    line.onpointerdown = (e) => {
      if (e.target.dataset.index == null) return;
      selected = Number(e.target.dataset.index);
      line.setPointerCapture(e.pointerId);
      drag = e.pointerId;
      draw();
    };
    line.onpointermove = (e) => {
      if (drag !== e.pointerId) return;
      const x = new DOMPoint(e.clientX, e.clientY).matrixTransform(
        line.getScreenCTM().inverse(),
      ).x;
      range.value = s.low + ((x - 16) / 288) * (s.high - s.low);
      update(range.valueAsNumber);
    };
    line.onlostpointercapture = () => {
      drag = null;
    };
    reset(0);
    const supplement = root.querySelector(".practice-extra");
    root.replaceChildren(view);
    if (supplement) root.append(supplement);
  }
})();
