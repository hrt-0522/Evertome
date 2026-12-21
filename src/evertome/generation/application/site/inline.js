// All SVG and controls are derived from fixed examples and bounded numeric inputs.
(() => {
  const ink = "#233f50",
    teal = "#08766b",
    rust = "#b44314",
    grid = "#c4d4d6";
  const fmt = (n) => (n !== 0 && Math.abs(n) < 0.0001 ? n.toExponential(3) : String(+n.toFixed(6)));
  const pair = (x, y) => `(${fmt(x)}, ${fmt(y)})`;
  const samples = (n, f) => Array.from({ length: n + 1 }, (_, i) => f(i));

  function axes(x0, x1, y0, y1, xName, yName) {
    const X = (x) => ((x - x0) * 244) / (x1 - x0),
      Y = (y) => ((y1 - y) * 170) / (y1 - y0);
    let marks = "";
    function line(points, color = teal, dashed = false, width = 2.4) {
      marks += `<polyline points="${points.map(([x, y]) => X(x) + "," + Y(y)).join(" ")}"
        fill="none" stroke="${color}" stroke-width="${width}" stroke-dasharray="${dashed ? "6 4" : "none"}"/>`;
    }
    function dot(x, y, color = rust, r = 4.5) {
      marks += `<circle cx="${X(x)}" cy="${Y(y)}" r="${r}" fill="${color}" stroke="white"/>`;
    }
    function rings(levels, ratio) {
      for (const l of levels) {
        marks += `<ellipse cx="${X(0)}" cy="${Y(0)}" rx="${X(Math.sqrt(l)) - X(0)}"
          ry="${Y(0) - Y(Math.sqrt(l / ratio))}" fill="none" stroke="${grid}" stroke-width="1.4"/>`;
      }
    }
    function draw() {
      return `<svg viewBox="0 0 320 220" aria-hidden="true" fill="${ink}">
        <path d="M44 23H288V193H44Z" stroke="${grid}" fill="#fafcfc"/>
        <text x="4" y="16">${yName}</text><text x="40" y="35" text-anchor="end">${y1}</text>
        <text x="40" y="193" text-anchor="end">${y0}</text>
        <text x="44" y="212">${x0}</text><text x="288" y="212" text-anchor="end">${x1}</text>
        <text x="166" y="212" text-anchor="middle">${xName}</text>
        <svg x="44" y="23" width="244" height="170" overflow="hidden">${marks}</svg></svg>`;
    }
    line(
      [
        [x0, 0],
        [x1, 0],
      ],
      "#80979d",
      false,
      1,
    );
    line(
      [
        [0, y0],
        [0, y1],
      ],
      "#80979d",
      false,
      1,
    );
    return { line, dot, rings, draw };
  }

  function secant(a, h) {
    const g = axes(-2.5, 4.5, -4, 17, "x", "x²");
    g.line(
      samples(112, (i) => {
        const x = i / 16 - 2.5;
        return [x, x * x];
      }),
      ink,
    );
    for (const d of [h, 0])
      g.line(
        [-2.5, 4.5].map((x) => [x, a * a + (2 * a + d) * (x - a)]),
        d ? teal : rust,
        !d,
      );
    g.dot(a + h, (a + h) ** 2, teal);
    g.dot(a, a * a);
    return [
      g.draw(),
      "実線は割線、破線は接線。曲線は x²。",
      `始点 ${pair(a, a * a)}\n終点 ${pair(a + h, (a + h) ** 2)}\n割線 2a + h ≈ ${fmt(2 * a + h)}\n接線 2a = ${fmt(2 * a)}`,
      `差は ${fmt(h)}。二乗を展開して h で割ると、余分に残るのは h だけです。点を動かしても、h を半分にすれば差も半分になります。`,
    ];
  }

  function difference(p) {
    const g = axes(-15, 0, -12, 1, "log₁₀ h", "log₁₀ 絶対誤差");
    const calc = (j) => {
      const h = Number("1e" + j),
        right = Math.exp(1 + h);
      return [(right - Math.E) / h, (right - Math.exp(1 - h)) / (2 * h)];
    };
    const error = (v) => Math.abs(v - Math.E);
    const logs = (v) => Math.log10(Math.max(1e-12, error(v)));
    const values = calc(p);
    for (const i of [0, 1]) {
      const c = i ? rust : teal;
      g.line(
        samples(15, (j) => [j - 15, logs(calc(j - 15)[i])]),
        c,
        !!i,
      );
      g.dot(p, logs(values[i]), c);
    }
    return [
      g.draw(),
      "実線は前進、破線は中心。丸は選んだ刻みでの実測値。下端は誤差 10⁻¹² 以下。",
      values
        .map(
          (v, i) =>
            `${i ? "中心" : "前進"} ≈ ${v.toFixed(11)}\n絶対誤差 ${error(v).toExponential(3)}`,
        )
        .join("\n"),
      (p < -5
        ? "近い値を引き、小さな h で割るため、丸め誤差が目立ち始めます。"
        : "中心差分では左右の二次の項が消え、打ち切り誤差が h² の程度まで小さくなります。") +
        "図の見積もりと違い、ブラウザで eˣ を計算した誤差にはばらつきがあります。",
    ];
  }

  function gradient(x, y) {
    const g = axes(-4, 4, -2.8, 2.8, "x₁", "x₂"),
      f = x * x + 2 * y * y;
    g.rings([0.5, 1, 2, 4, 6, 8], 2);
    if (f) {
      g.line(
        samples(96, (i) => [
          Math.sqrt(f) * Math.cos((i * Math.PI) / 48),
          Math.sqrt(f / 2) * Math.sin((i * Math.PI) / 48),
        ]),
        ink,
        true,
        1.6,
      );
      const u = x * 1.4,
        v = y * 1.8,
        t = Math.atan2(4 * y, 2 * x);
      const size = Math.min(0.22, Math.hypot(x * 0.4, y * 0.8) * 0.55);
      const wing = (angle) => [u - size * Math.cos(angle), v - size * Math.sin(angle)];
      g.line([[x, y], [u, v], wing(t + 0.55), [u, v], wing(t - 0.55)], rust, false, 3);
    }
    g.dot(x, y, teal, 3.5);
    return [
      g.draw(),
      "実線の高さは内から 0.5、1、2、4、6、8。破線は現在の高さ。矢印は勾配の 1/5。",
      `f = ${fmt(f)}\n∂f/∂x₁ = ${fmt(2 * x)}　∂f/∂x₂ = ${fmt(4 * y)}\n∇f = ${pair(2 * x, 4 * y)}ᵀ`,
      f
        ? `片方を固定すると、その項の微分は 0。残る傾きは 2x₁ と 4x₂ です。等高線に沿う方向では一次の変化が消えるので、矢印は線に垂直です。`
        : "原点ではどちらの傾きも 0 です。ここが谷底で、矢印の長さも 0 になります。",
    ];
  }

  function chain(x) {
    const u = 1 + Math.exp(-x),
      y = 1 / u,
      outer = -y * y,
      inner = -Math.exp(-x);
    const g = axes(-4, 4, 0, 1, "x", "y");
    g.line(samples(80, (i) => [i / 10 - 4, 1 / (1 + Math.exp(4 - i / 10))]));
    g.line(
      [-4, 4].map((z) => [z, y + outer * inner * (z - x)]),
      rust,
      true,
    );
    g.dot(x, y);
    return [
      g.draw(),
      "実線は y = 1/u、破線はその点での接線。",
      `u = 1 + e⁻ˣ ≈ ${fmt(u)}\ny = 1/u ≈ ${fmt(y)}\ndy/du ≈ ${fmt(outer)}\ndu/dx ≈ ${fmt(inner)}\ndy/dx ≈ ${fmt(outer * inner)}`,
      `x が増えると u は減り、u が減ると y は増えます。傾きの積 (${fmt(outer)}) × (${fmt(inner)}) が正なので、接線は右上がりです。`,
    ];
  }

  function descent(rate, k) {
    const history = [-2],
      f = (x) => (x - 1) ** 2 + 1;
    for (let i = 0; i < k; i++) history.push(history[i] - rate * (2 * history[i] - 2));
    const x = history[k],
      slope = 2 * x - 2,
      factor = 1 - 2 * rate;
    const g = axes(-2.5, 4.5, 0, 14, "x", "f(x)");
    g.line(
      samples(70, (i) => [i / 10 - 2.5, f(i / 10 - 2.5)]),
      ink,
    );
    g.line(
      history.map((z) => [z, f(z)]),
      teal,
      true,
    );
    history.forEach((z) => g.dot(z, f(z), teal, 3));
    g.dot(x, f(x));
    return [
      g.draw(),
      "小さい点は通過点、大きい点は現在地。破線は更新順。",
      `${k} 歩目　x ≈ ${fmt(x)}\nf(x) ≈ ${fmt(f(x))}\nf′(x) ≈ ${fmt(slope)}\n次の x ≈ ${fmt(x)} − ${rate} × (${fmt(slope)})\n≈ ${fmt(x - rate * slope)}`,
      `谷底までの距離は |1 − 2η| = ${fmt(Math.abs(factor))} 倍。` +
        (factor === 0
          ? "一歩で谷底に着きます。"
          : factor === -1
            ? "両側の同じ高さを往復します。"
            : factor < 0
              ? "符号が反転するので、谷をまたぎながら近づきます。"
              : "同じ側から近づくにつれ、傾きも歩幅も小さくなります。"),
    ];
  }

  function paths(rate, k) {
    const g = axes(-5, 2, -3, 3, "θ₁", "θ₂");
    g.rings([1, 4, 9, 16, 25, 36, 49, 64, 81], 10);
    function trace(r, ref) {
      const points = samples(k, (i) => [-4 * (1 - r) ** i, 1.5 * (1 - 10 * r) ** i]);
      const [x, y] = points[k];
      const exit = points.findIndex(([, b]) => Math.abs(b) > 3);
      g.line(exit < 0 ? points : points.slice(0, exit + 1), ref ? ink : teal, ref);
      if (!ref) points.forEach(([a, b]) => g.dot(a, b, teal, 2.6));
      g.dot(x, y, ref ? ink : rust);
      return `η = ${r}　${pair(x, y)}\nf ≈ ${fmt((x * x + 10 * y * y) / 2)}`;
    }
    const ref = rate === 0.08 ? 0.18 : 0.08,
      baseline = trace(ref, true),
      active = trace(rate, false);
    return [
      g.draw(),
      `実線は選択値、破線は比較用の η = ${ref}。灰色は等高線。枠を出た後は数値だけを追います。`,
      `${k} 歩目　(θ₁, θ₂)\n${active}\n${baseline}`,
      `θ₁ は ${fmt(1 - rate)} 倍、θ₂ は ${fmt(1 - 10 * rate)} 倍。` +
        (rate === 0.21
          ? "θ₂ の符号が反転し、振れ幅が毎回 10% ずつ増すため発散します。"
          : rate === 0.18
            ? "θ₂ の符号が反転しても絶対値は縮むので、ジグザグに進みながら収束します。"
            : rate === 0.08
              ? "θ₂ がすぐに小さくなり、そこからは θ₁ の減り方で速さが決まります。"
              : "θ₁ が毎回 2% しか縮まないため、30 歩でも谷底まで距離が残ります。"),
    ];
  }

  const rates = [0.02, 0.08, 0.18, 0.21];
  const examples = new Map([
    [
      "secant",
      ["割線を接線に近づける", secant, ["点 a", -2, 2, 0.1, 1], ["Δx = h", 0.01, 2, 0.01, 2]],
    ],
    [
      "difference",
      ["eˣ の x = 1 での誤差", difference, ["刻み h", -15, 0, 1, -5, (p) => "10^" + p]],
    ],
    [
      "gradient",
      ["等高線の上で向きを読む", gradient, ["x₁", -2, 2, 0.1, 1], ["x₂", -1.5, 1.5, 0.1, 1]],
    ],
    ["chain", ["x → u → y と傾きをたどる", chain, ["x", -3, 3, 0.1, 0]]],
    [
      "descent",
      ["−2 から一歩ずつ進む", descent, ["学習率 η", 0.05, 1, 0.05, 0.2], ["歩数 k", 0, 10, 1, 0]],
    ],
    [
      "paths",
      [
        "同じ出発点から比べる",
        (i, k) => paths(rates[i], k),
        ["学習率 η", 0, 3, 1, 2, (i) => rates[i]],
        ["歩数 k", 0, 30, 1, 30],
      ],
    ],
  ]);

  for (const root of document.querySelectorAll("div[data-inline]")) {
    const spec = examples.get(root.dataset.inline);
    if (!spec) continue;
    const [title, plot, ...controls] = spec;
    const content = document.createElement("div");
    content.innerHTML = `<header>${title}<button type="button">初期値に戻す</button></header>
      <div class="explore"><div><div class="graph"></div><div class="trace"></div></div>
      <div>${controls
        .map(
          ([name, min, max, step, value]) => `<label>${name}<b></b>
      <input type="range" aria-label="${name}" min="${min}" max="${max}" step="${step}" value="${value}"></label>`,
        )
        .join("")}
      ${plot === descent ? '<button type="button" class="step">一歩進む</button>' : ""}
      <output aria-live="polite"></output><p></p></div></div>`;
    const find = (s) => content.querySelector(s);
    const inputs = [...content.querySelectorAll("input")];
    const step = find(".step");
    function update() {
      const args = inputs.map((input, i) => {
        const n = input.valueAsNumber,
          convert = controls[i][5];
        const label = String(convert ? convert(n) : n);
        input.previousElementSibling.textContent = label;
        input.setAttribute("aria-valuetext", label);
        return n;
      });
      if (step) step.disabled = args[1] >= 10;
      const [svg, legend, result, why] = plot(...args);
      find(".graph").innerHTML = svg;
      find(".trace").textContent = legend;
      find("output").textContent = result;
      find("p").textContent = why;
    }
    content.addEventListener("input", update);
    find("button").onclick = () => {
      inputs.forEach((input) => (input.value = input.defaultValue));
      update();
    };
    if (step)
      step.onclick = () => {
        inputs[1].stepUp();
        update();
      };
    update();
    root.replaceChildren(content);
  }
})();
