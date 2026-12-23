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
        "桁落ちの様子を分子で見ましょう。e¹⁺ʰ − e¹ ≈ " +
        (Math.exp(1 + Number("1e" + p)) - Math.E).toExponential(5) +
        "。中心差分の絶対誤差は h = 10⁻⁵ のときの約 " +
        (error(values[1]) / error(calc(-5)[1])).toPrecision(3) +
        " 倍です。",
    ];
  }

  function gradient(x, y, angle) {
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
    const next = [0.8 * x, 0.6 * y];
    g.line([[x, y], next], teal, true, 3);
    g.dot(...next, teal, 3);
    g.dot(x, y, ink, 4);
    return [
      g.draw() + surface(x, y, angle),
      "上の等高線で点を動かし、下の曲面を左右にドラッグして回します。実線の高さは内から 0.5、1、2、4、6、8。破線は現在の高さ。矢印は勾配の 1/5、点線は η = 0.1 の下りの一歩。",
      `f = ${fmt(f)}\n∂f/∂x₁ = ${fmt(2 * x)}　∂f/∂x₂ = ${fmt(4 * y)}\n∇f = ${pair(2 * x, 4 * y)}ᵀ\n下り → ${pair(...next)}、高さ ${fmt(next[0] ** 2 + 2 * next[1] ** 2)}`,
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
      g.draw() +
        `<div class="flow">x = ${x} → u ≈ ${fmt(u)} → y ≈ ${fmt(y)}<br>Δx × (${fmt(inner)}) → Δu<br>Δu × (${fmt(outer)}) → Δy</div>`,
      "実線は y = 1/u、破線はその点での接線。",
      `u = 1 + e⁻ˣ ≈ ${fmt(u)}\ny = 1/u ≈ ${fmt(y)}\ndy/du ≈ ${fmt(outer)}\ndu/dx ≈ ${fmt(inner)}\ndy/dx ≈ ${fmt(outer * inner)}`,
      `x が増えると u は減り、u が減ると y は増えます。傾きの積 (${fmt(outer)}) × (${fmt(inner)}) が正なので、接線は右上がりです。`,
    ];
  }

  function descent(rate, k, rule) {
    const history = [-2],
      f = (x) => (x - 1) ** 2 + 1;
    const advance = rule || ((x) => x - rate * (2 * x - 2));
    for (let i = 0; i <= k; i++) history.push(advance(history[i]));
    const next = history.pop();
    const x = history[k],
      slope = 2 * x - 2,
      factor = 1 - 2 * rate;
    const radius = Math.max(3.5, ...history.map((z) => Math.ceil(Math.abs(z - 1))));
    const g = axes(1 - radius, 1 + radius, 0, Math.ceil(radius ** 2 + 1), "x", "f(x)");
    g.line(
      samples(70, (i) => [1 + radius * (i / 35 - 1), f(1 + radius * (i / 35 - 1))]),
      ink,
    );
    g.line(
      history.map((z) => [z, f(z)]),
      teal,
      true,
    );
    if (!k) {
      g.line(
        [
          [x, f(x)],
          [next, f(next)],
        ],
        teal,
        true,
      );
      g.dot(next, f(next), teal, 3);
    }
    history.forEach((z) => g.dot(z, f(z), teal, 3));
    g.dot(x, f(x));
    return [
      g.draw(),
      k
        ? "小さい点は通過点、大きい点は現在地。破線は更新順。"
        : "大きい点は出発点、小さい点は次の位置。",
      `${k} 歩目　x ≈ ${fmt(x)}\nf(x) ≈ ${fmt(f(x))}\nf′(x) ≈ ${fmt(slope)}\n次の x ≈ ${fmt(next)}`,
      rule
        ? `編集した式では、次の一歩で谷底との距離は ${fmt(Math.abs(x - 1))} から ${fmt(Math.abs(next - 1))} になります。本文の式の倍率と比べてみましょう。`
        : `谷底までの距離は |1 − 2η| = ${fmt(Math.abs(factor))} 倍。` +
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
    const ref = rate === 0.18 ? 0.21 : 0.18,
      baseline = trace(ref, true),
      active = trace(rate, false);
    return [
      g.draw(),
      `実線は選択値、破線は比較用の η = ${ref}。灰色は等高線。枠を出た後は数値だけを追います。`,
      `${k} 歩目　(θ₁, θ₂)\n${active}\n${baseline}`,
      `θ₁ は ${fmt(1 - rate)} 倍、θ₂ は ${fmt(1 - 10 * rate)} 倍。` +
        (rate === 0.2
          ? "倍率 −1 で、θ₂ は ±1.5 を往復します。θ₁ が縮んでも f は 11.25 に近づきます。"
          : rate === 0.21
            ? "θ₂ の符号が反転し、振れ幅が毎回 10% ずつ増すため発散します。"
            : rate === 0.18
              ? "θ₂ の符号が反転しても絶対値は縮むので、ジグザグに進みながら収束します。"
              : rate === 0.08
                ? "θ₂ がすぐに小さくなり、そこからは θ₁ の減り方で速さが決まります。"
                : "θ₁ が毎回 2% しか縮まないため、30 歩でも谷底まで距離が残ります。"),
    ];
  }

  const rates = [0.02, 0.08, 0.18, 0.2, 0.21];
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
      [
        "等高線の上で向きを読む",
        gradient,
        ["x₁", -2, 2, 0.1, 1],
        ["x₂", -1.5, 1.5, 0.1, 1],
        ["回転角（度）", -180, 180, 1, -35],
      ],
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
        ["学習率 η", 0, 4, 1, 2, (i) => rates[i].toFixed(2)],
        ["歩数 k", 0, 30, 1, 30],
      ],
    ],
  ]);

  // Orthographic projection of a quadratic surface. Each mesh vertex is in world coordinates.
  function surface(x, y, degrees) {
    const phi = (degrees * Math.PI) / 180,
      c = Math.cos(phi),
      s = Math.sin(phi);
    const f = (a, b) => a * a + 2 * b * b;
    const point = (a, b, z = f(a, b)) => [
      160 + 42 * (a * c - b * s),
      159 + 19 * (a * s + b * c) - 10 * z,
    ];
    const path = (ps, color, width = 1, dash = "none") =>
      `<polyline points="${ps.join(" ")}" stroke="${color}" stroke-width="${width}" stroke-dasharray="${dash}" fill="none"/>`;
    const mesh = [];
    for (let i = -8; i <= 8; i++) {
      const a = i / 4;
      mesh.push(
        path(
          samples(24, (j) => point(a, (j - 12) / 8)),
          grid,
        ),
        path(
          samples(24, (j) => point((j - 12) / 6, a * 0.75)),
          grid,
        ),
      );
    }
    const [u, v] = point(x, y),
      [a, b] = point(0.8 * x, 0.6 * y);
    const label = (pos, name) => `<text x="${pos[0]}" y="${pos[1]}" fill="${ink}">${name}</text>`;
    return `<svg class="surface" viewBox="0 0 320 220" aria-hidden="true">
      ${mesh.join("")}${path([point(2.5, 0, 0), point(0, 0), point(0, 2, 0)], ink)}
      ${path([point(0, 0), point(0, 0, 12)], ink)}${label(point(0, 0, 12.5), "f")}
      ${label(point(2.65, 0, 0), "x₁")}${label(point(0, 2.2, 0), "x₂")}
      ${path([point(x, y, 0), [u, v]], ink, 1.5, "4 3")}
      ${path(
        samples(12, (i) => point(x * (1 - (0.2 * i) / 12), y * (1 - (0.4 * i) / 12))),
        teal,
        3,
        "4 2",
      )}
      <circle cx="${a}" cy="${b}" r="4" fill="${teal}"/><circle cx="${u}" cy="${v}" r="5" fill="${ink}"/></svg>`;
  }

  // Parse a small arithmetic language. No property access, calls, loops or host bindings.
  function compile(source, rate) {
    const tokens = source.match(/\d+(?:\.\d+)?|[a-z]+|[^\s]/g) || [];
    if (tokens.length > 48 || source.length > 100) throw Error("式は100文字・48要素以内です。");
    let i = 0;
    function expr(min = 0) {
      const token = tokens[i++];
      let run;
      if (token === "(") {
        run = expr();
        if (tokens[i++] !== ")") throw Error("閉じ括弧が必要です。");
      } else if (token === "-") {
        const r = expr(3);
        run = (x) => -r(x);
      } else if (token === "x") run = (x) => x;
      else if (token === "eta") run = () => rate;
      else if (token === "grad") run = (x) => 2 * x - 2;
      else if (/^\d/.test(token)) run = () => Number(token);
      else throw Error("数値、x、eta、grad と四則演算、括弧だけが使えます。");
      while (i < tokens.length) {
        const op = tokens[i],
          prec = op === "+" || op === "-" ? 1 : op === "*" || op === "/" ? 2 : 0;
        if (prec <= min) break;
        i++;
        const l = run,
          r = expr(prec);
        run = (x) => {
          const a = l(x),
            b = r(x);
          if (op === "/" && b === 0) throw Error("0 では割れません。");
          const z = op === "+" ? a + b : op === "-" ? a - b : op === "*" ? a * b : a / b;
          if (!Number.isFinite(z) || Math.abs(z) > 10000)
            throw Error("計算範囲を超えました。歩数か倍率を下げましょう。");
          return z;
        };
      }
      return run;
    }
    const fn = expr();
    if (i !== tokens.length) throw Error("演算子と括弧を確認してください。");
    return (x) => {
      const y = fn(x);
      if (!Number.isFinite(y) || Math.abs(y) > 999) throw Error("位置は −999 から 999 までです。");
      return y;
    };
  }
  function button(parent, label, action) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = label;
    b.onclick = action;
    parent.append(b);
    return b;
  }

  // Answers remain hidden until the reader has made a prediction.
  function exam(root, mode, lesson) {
    const boundary = mode === "boundary",
      vector = mode === "direction";
    let index = 0;
    const el = document.createElement("div");
    el.innerHTML = `<header>${boundary ? "200 歩の先を読む" : vector ? "勾配と下りの向き" : "微分係数を見積もる"}<button type="button">やり直す</button></header>
    <b></b>
    ${
      boundary
        ? '<label>学習率 η <span></span><input type="range" min="0.15" max="0.25" step="0.001" value="0.199"></label><label>振れ幅の予想<select><option value="">選んでください</option><option>収束</option><option>往復</option><option>発散</option></select></label>'
        : (vector
            ? ["∂f/∂x₁", "∂f/∂x₂", "下りの向き 第1成分", "下りの向き 第2成分"]
            : ["予想した f′(x)"]
          )
            .map((name) => `<label>${name}<input type="number" step="any"></label>`)
            .join("")
    }
    <div class="actions"></div><output hidden aria-live="polite"></output><div class="history"></div>`;
    const $ = (s) => el.querySelector(s),
      out = $("output"),
      fields = [...el.querySelectorAll("input")];
    function clear() {
      out.hidden = true;
      out.textContent = "";
      next.hidden = true;
      $("b").textContent = boundary
        ? "出発点 (−4, 1.5) からの変化"
        : lesson.trials[index].condition;
      if (boundary) {
        $("span").textContent = fields[0].valueAsNumber.toFixed(3);
        $("select").value = "";
      } else fields.forEach((f) => (f.value = ""));
    }
    function show(message) {
      out.hidden = false;
      out.textContent = message;
    }
    const log = new Map();
    function check() {
      const nums = fields.map((f) => f.valueAsNumber);
      if (nums.some((n) => !Number.isFinite(n)) || (boundary && !$("select").value))
        return show("先に予想を入れてください。");
      const [x, y] = lesson.trials[index].values,
        h = 1e-5;
      let ok, why;
      if (boundary) {
        const r = nums[0],
          m = 1 - 10 * r;
        const positions = samples(200, (k) => [-4 * (1 - r) ** k, 1.5 * m ** k]);
        const loss = ([u, v]) => (u * u + 10 * v * v) / 2;
        const kind = r === 0.2 ? "往復" : r < 0.2 ? "収束" : "発散";
        ok = $("select").value === kind;
        why =
          `${kind}　1 − 10η = ${fmt(m)}\nθ₂（199 → 200 歩）\n${fmt(positions[199][1])} → ${fmt(positions[200][1])}\nf は 19.25 → ${loss(positions[200]).toPrecision(6)}\n` +
          (r === 0.2
            ? "符号だけが反転し、±1.5 を往復します。θ₁ が縮んでも 5 × 1.5² = 11.25 が残ります。"
            : `倍率の絶対値が 1 ${r < 0.2 ? "未満なので振れ幅が縮みます。" : "を超えるので振れ幅が広がります。"}`);
        log.set(r, `η ${r.toFixed(3)}　${kind}　${loss(positions[200]).toExponential(3)}`);
        $(".history").textContent = "200 歩後の f\n" + [...log.values()].join("\n");
      } else if (vector) {
        const a = 2 * x + y,
          b = x + 6 * y,
          [u, v, dx, dy] = nums;
        const f = (s, t) => s * s + s * t + 3 * t * t;
        const numeric = [
          (f(x + h, y) - f(x - h, y)) / (2 * h),
          (f(x, y + h) - f(x, y - h)) / (2 * h),
        ];
        const down = Math.abs(a * dy - b * dx) < 1e-4 * Math.hypot(dx, dy) && a * dx + b * dy < 0;
        ok = u === a && v === b && down;
        why = `∇f = (2x₁ + x₂, x₁ + 6x₂) = ${pair(a, b)}\n数値勾配 ≈ ${pair(...numeric)}\n交差項を片方ずつ微分すると (x₂, x₁) が残ります。増加は勾配、最も急な下りは ${pair(-a, -b)} と同じ向きです。`;
      } else {
        const f = (z) => z ** 3 - 3 * z,
          d = 3 * x * x - 3;
        ok = nums[0] === d;
        why = `f′(x) = 3x² − 3 = ${d}\n中心差分 ≈ ${((f(x + h) - f(x - h)) / (2 * h)).toFixed(11)}\n−3x の傾きは −3。左右を引くと二次の項は消え、三次の項から h² 程度のずれが残ります。`;
      }
      show((ok ? "予想と一致しました。" : "予想との違いを見直しましょう。") + "\n" + why);
      next.hidden = false;
    }
    button($(".actions"), boundary ? "200 歩試す" : "計算と照合", check);
    const next = button($(".actions"), "別の条件へ", () => {
      index = 1 - index;
      if (boundary) fields[0].value = lesson.trials[index].values[0];
      clear();
    });
    $("button").onclick = () => {
      index = 0;
      if (boundary) fields[0].value = 0.199;
      log.clear();
      $(".history").textContent = "";
      clear();
    };
    el.oninput = (e) => {
      if (e.target.type === "range") clear();
      else {
        out.hidden = true;
        next.hidden = true;
      }
    };
    clear();
    root.replaceChildren(el);
  }

  const defaultRule = "x - eta * grad";
  function explore(root, mode, lesson) {
    const spec = examples.get(mode);
    if (!spec && mode !== "compare") return;
    const [title, plot, ...controls] = spec || ["条件を変えて比べる", null];
    const content = document.createElement("div");
    content.innerHTML = `<header>${title}<button type="button">初期値に戻す</button></header>
      <div class="predict"></div>
      <div class="explore"><div class="drawing"><div class="graph"></div><div class="trace"></div></div>
      <div class="knobs">${controls
        .map(
          ([name, min, max, step, value]) => `<label>${name}<b></b>
        <input type="range" aria-label="${name}" min="${min}" max="${max}" step="${step}" value="${value}"></label>`,
        )
        .join("")}
      ${
        plot === descent
          ? `<button type="button" class="step">一歩進む</button>
      <div class="program"><label>eta = <input type="number" min=".05" max="1" step=".05" value="0.2"></label>
      <label>x ← <input type="text" spellcheck="false" maxlength="100" value="${defaultRule}"></label>
      grad = 2*x - 2　四則演算と括弧が使えます。<div role="alert"></div></div>`
          : ""
      }
      <output aria-live="polite"></output><p></p></div></div>
      <div class="verdict" aria-live="polite"></div>`;
    const find = (s) => content.querySelector(s),
      graph = find(".graph");
    const inputs = [...content.querySelectorAll("input[type=range]")];
    const step = find(".step"),
      eta = find("[type=number]"),
      code = find("[type=text]");
    const predict = find(".predict"),
      verdict = find(".verdict");
    const work = lesson && plot ? document.createElement("details") : null;
    if (work) {
      work.className = "practice-work";
      work.innerHTML = "<summary>図と計算を開く</summary>";
      const panel = find(".explore");
      panel.before(work);
      work.append(panel);
    }
    const formula = mode === "secant" && root.previousElementSibling?.previousElementSibling;
    const fields = [];
    let manual = false,
      trialIndex = 0,
      choice = -1,
      explained = false;
    if (mode === "secant") {
      const wrap = document.createElement("div");
      wrap.className = "equation";
      wrap.innerHTML = `<span>f(x) = x²</span>　<label>a = <input type="number" min="-2" max="2" step="0.1" value="1"></label>
      <label>h = <input type="number" min="0.01" max="2" step="0.01" value="2"></label>
      <div>( (a + h)² − a² ) / h = 2a + h = <strong></strong></div><small>点を左右にドラッグするか、式の値を入力します。</small>`;
      fields.push(...wrap.querySelectorAll("input"));
      if (formula?.hasAttribute("data-secant-formula")) {
        formula.after(wrap);
        const details = document.createElement("details");
        details.innerHTML = "<summary>a = 1 の式変形を読む</summary>";
        formula.before(details);
        details.append(formula);
      } else content.querySelector("header").after(wrap);
      fields.forEach((field, i) => {
        field.oninput = () => {
          if (field.validity.valid && field.value !== "") {
            inputs[i].value = field.value;
            change();
          }
        };
        field.onchange = () => (field.value = inputs[i].value);
      });
    }
    function draw() {
      const args = inputs.map((input, i) => {
        const n = input.valueAsNumber,
          convert = controls[i][5],
          label = String(convert ? convert(n) : n);
        input.previousElementSibling.textContent = label;
        input.setAttribute("aria-valuetext", label);
        return n;
      });
      if (!plot) return;
      if (fields.length) {
        fields.forEach((f, i) => {
          if (f !== document.activeElement) f.value = args[i];
        });
        fields[0].closest(".equation").querySelector("strong").textContent = fmt(
          2 * args[0] + args[1],
        );
      }
      if (step) step.disabled = args[1] >= 10;
      let data;
      try {
        if (step) {
          if (!eta.value || !eta.validity.valid)
            throw Error("eta は 0.05 から 1 まで 0.05 刻みです。");
          if (code.value.trim() !== defaultRule) args.push(compile(code.value, args[0]));
          find("[role=alert]").textContent = "";
        }
        data = plot(...args);
      } catch (e) {
        if (!step) throw e;
        find("[role=alert]").textContent = e.message + " 図は直前の結果です。";
        step.disabled = true;
        return;
      }
      const [svg, legend, result, why] = data;
      graph.innerHTML = svg;
      find(".trace").textContent = legend;
      find("output").textContent = result;
      find(".knobs p").textContent = why;
      if (mode === "secant")
        graph.querySelectorAll("circle").forEach((node, i) => {
          node.setAttribute("data-handle", 1 - i);
          node.setAttribute("r", "6");
        });
    }
    function ask() {
      if (!lesson) return;
      const t = lesson.trials[trialIndex];
      choice = -1;
      explained = false;
      if (work) work.open = false;
      predict.replaceChildren();
      verdict.replaceChildren();
      const question = document.createElement("p");
      question.textContent =
        (trialIndex ? "別の条件で　" : "予想する　") + t.condition + "　" + t.question;
      predict.append(question);
      const options = document.createElement("div");
      options.className = "actions";
      predict.append(options);
      t.options.forEach((label, i) => {
        const b = button(options, label, () => {
          choice = i;
          [...options.children].forEach((el, j) =>
            el.setAttribute("aria-pressed", String(j === i)),
          );
          run.disabled = false;
        });
        b.setAttribute("aria-pressed", "false");
      });
      const run = button(predict, "この条件で試す", () => {
        manual = true;
        if (step) {
          eta.value = t.values[0];
          code.value = defaultRule;
        }
        if (work) work.open = true;
        t.values.forEach((v, i) => (inputs[i].value = v));
        draw();
        if (!plot) {
          const row = document.createElement("p");
          row.textContent = t.condition;
          graph.replaceChildren(row);
          find("output").textContent = lesson.observe || "条件と結果の比較";
        }
        explained = true;
        const note = document.createElement("p");
        note.textContent =
          (choice === t.correct
            ? "予想どおりです。"
            : "予想は「" + t.options[choice] + "」。結果と比べましょう。") +
          "　" +
          t.condition +
          "　" +
          (lesson.answer_order === "reason-first"
            ? t.why + " " + t.result
            : t.result + " " + t.why);
        verdict.replaceChildren(note);
        button(verdict, "やり直す", () => {
          ask();
          predict.querySelector("button").focus();
        });
        button(verdict, trialIndex ? "最初の条件へ" : "別の条件へ", () => {
          trialIndex = 1 - trialIndex;
          ask();
          predict.querySelector("button").focus();
        });
        options.querySelectorAll("button").forEach((b) => (b.disabled = true));
        run.disabled = true;

        verdict.className = "verdict feedback";
        predict.after(verdict);
      });
      run.disabled = true;
      if (!plot) {
        graph.replaceChildren();
        find("output").textContent = "予想を選び、条件を試す";
      }
    }
    function change() {
      manual = true;
      if (explained) ask();
      if (work) work.open = true;
      draw();
    }
    inputs.forEach(
      (input, i) =>
        (input.oninput = () => {
          if (step && i === 0) eta.value = input.value;
          change();
        }),
    );
    if (step) {
      find(".knobs").addEventListener("focusin", () => (manual = true));
      step.onclick = () => {
        inputs[1].stepUp();
        change();
      };
      eta.oninput = () => {
        if (eta.value && eta.validity.valid) inputs[0].value = eta.value;
        change();
      };
      code.oninput = change;
      // Only observe scroll position while the explanation is on screen.
      const story = document.createElement("div");
      story.className = "story";
      const reduced = matchMedia("(prefers-reduced-motion: reduce)");
      let current = -1;
      const captions = [
        "本文の η = 0.2 で追います。出発点の傾きは −6。負の傾きを引くので右へ進みます。",
        "1 歩目は −2 + 1.2 = −0.8。",
        "2 歩目は −0.8 + 0.72 = −0.08。",
        "10 歩後。谷底に近づくにつれ、更新幅も縮みます。",
      ];
      const notes = captions.map((text, i) => {
        const p = document.createElement("p");
        p.textContent = text;
        story.append(p);
        return p;
      });
      const toggle = button(story, "スクロールに合わせる", () => {
        reset();
        manual = false;
        current = -1;
        sync();
      });
      const sync = () => {
        if (manual || reduced.matches) return;
        const stage = notes.reduce(
          (k, p, i) => (p.getBoundingClientRect().top <= innerHeight * 0.62 ? i : k),
          0,
        );
        if (stage === current) return;
        current = stage;
        inputs[1].value = [0, 1, 2, 10][stage];
        draw();
        notes.forEach((p, i) => p.classList.toggle("active", i === stage));
      };
      if (lesson) {
        find(".drawing").append(story);
        const watch = new IntersectionObserver((entries) => {
          if (entries[0].isIntersecting) {
            window.addEventListener("scroll", sync, { passive: true });
            sync();
          } else window.removeEventListener("scroll", sync);
        });
        watch.observe(story);
        reduced.onchange = () => {
          toggle.hidden = reduced.matches;
        };
        toggle.hidden = reduced.matches;
      }
    }
    function reset() {
      manual = true;
      inputs.forEach((f) => (f.value = f.defaultValue));
      if (step) {
        eta.value = 0.2;
        code.value = defaultRule;
      }
      trialIndex = 0;
      ask();
      draw();
    }
    find("header button").onclick = reset;

    let drag = null;
    graph.onpointerdown = (e) => {
      const handle = e.target.getAttribute("data-handle");
      const rotating = e.target.closest(".surface");
      if (handle === null && !rotating && mode !== "gradient") return;
      const svg = e.target.closest(".surface") || graph.querySelector("svg");
      drag = {
        handle: Number(handle),
        rotating,
        rect: svg.getBoundingClientRect(),
        x: e.clientX,
        angle: inputs[2]?.valueAsNumber,
      };
      graph.setPointerCapture(e.pointerId);
      e.preventDefault();
    };
    graph.onpointermove = (e) => {
      if (!drag || !graph.hasPointerCapture(e.pointerId)) return;
      const rect = drag.rect,
        X = (((e.clientX - rect.left) * 320) / rect.width - 44) / 244;
      if (drag.rotating) inputs[2].value = drag.angle + ((e.clientX - drag.x) * 180) / rect.width;
      else if (mode === "gradient") {
        inputs[0].value = 8 * X - 4;
        inputs[1].value = 2.8 - (5.6 * (((e.clientY - rect.top) * 220) / rect.height - 23)) / 170;
      } else inputs[drag.handle].value = 7 * X - 2.5 - (drag.handle ? inputs[0].valueAsNumber : 0);
      change();
    };
    graph.onlostpointercapture = () => (drag = null);
    ask();
    draw();
    root.replaceChildren(content);
    const original = root.nextElementSibling;
    if (lesson && original?.tagName === "FIGURE" && !original.querySelector("img.lesson-diagram")) {
      const ref = document.createElement("details");
      ref.className = "reference-figure";
      const summary = document.createElement("summary");
      summary.textContent =
        "元の図を参照　" + (original.querySelector("figcaption b")?.textContent || "");
      original.before(ref);
      ref.append(summary, original);
    }
  }
  for (const root of document.querySelectorAll("div[data-inline]")) {
    const extra = root.querySelector(".practice-extra");
    const mode = root.dataset.inline,
      lesson = JSON.parse(root.dataset.practice || "null");
    if (lesson && ["derivative", "direction", "boundary"].includes(mode)) exam(root, mode, lesson);
    else explore(root, mode, lesson);
    if (extra) root.append(extra);
  }
})();
