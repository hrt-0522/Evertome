for (const box of document.querySelectorAll(".lesson-gradient")) {
  const [play, pause, step, reset] = box.querySelectorAll("button");
  const rows = box.querySelectorAll("li");
  const dot = box.querySelector("circle");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const rate = box.querySelector("input");
  const error = box.querySelector('[role="alert"]');
  const initial = Array.from(rows, row => [row.textContent, row.dataset.x, row.dataset.y]);
  const start = Number(box.dataset.start);
  let timer, index = 0;
  function stop() {
    clearInterval(timer);
    timer = undefined;
    pause.disabled = true;
    play.disabled = reduced.matches || !!error?.textContent;
    play.title = reduced.matches ? "動きを抑える設定です。一歩進むを使えます" : "";
  }
  function show(i) {
    index = i;
    const row = rows[i];
    dot.setAttribute("cx", row.dataset.x);
    dot.setAttribute("cy", row.dataset.y);
    box.querySelector("output").value = row.textContent;
    step.disabled = i === rows.length - 1;
    if (step.disabled) stop();
  }
  function recalculate() {
    const r = rate.valueAsNumber;
    const valid = r > 0 && r <= 1.5;
    error.textContent = valid ? "" : "学習率は 0 より大きく 1.5 以下にしてください。";
    stop();
    if (!valid) {
      step.disabled = true;
      return;
    }
    const values = Array.from(rows, (_, i) => start * (1 - 2*r) ** i);
    const scale = Math.max(...values.map(Math.abs)) || 1;
    const format = n => Number(n.toPrecision(6)).toString();
    rows.forEach((row, i) => {
      if (r === Number(rate.defaultValue)) {
        [row.textContent, row.dataset.x, row.dataset.y] = initial[i];
        return;
      }
      const x = values[i], u = x / scale;
      row.textContent = i + " 歩目：x = " + format(x) + "、損失 = " + format(x*x);
      row.dataset.x = 160 + 140*u;
      row.dataset.y = 164 - 144*u*u;
    });
    show(0);
  }
  // 旧ページがキャッシュに残っていても、生成済みの数表で操作できる。
  if (rate) {
    rate.oninput = recalculate;
    box.querySelector(".lesson-rate").hidden = false;
  }
  play.onclick = () => {
    if (step.disabled) show(0);
    play.disabled = true;
    pause.disabled = false;
    timer = setInterval(() => show(index + 1), 750);
  };
  pause.onclick = stop;
  step.onclick = () => { stop(); show(index + 1); };
  reset.onclick = () => {
    if (rate) {
      rate.value = rate.defaultValue;
      recalculate();
    } else {
      stop();
      show(0);
    }
  };
  reduced.addEventListener("change", stop);
  addEventListener("pagehide", stop);
  stop();
  play.parentElement.hidden = false;
}
