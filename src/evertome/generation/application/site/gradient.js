for (const box of document.querySelectorAll(".lesson-gradient")) {
  const [play, pause, step, reset] = box.querySelectorAll("button");
  const workspace = box.closest(".lesson-workspace");
  const rows = workspace ? workspace.querySelectorAll("tbody tr") : box.querySelectorAll("li");
  const marks = box.querySelectorAll(".positions circle");
  const dot = box.querySelector(workspace ? ".current" : "circle");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const rate = box.querySelector("input");
  const error = box.querySelector('[role="alert"]');
  const initial = Array.from(rows, row => row.cloneNode(true));
  const start = Number(box.dataset.start);
  const initialRate = workspace ? Number(box.dataset.percent)/100 : Number(rate?.defaultValue);
  let timer, index = 0;
  function stop() {
    clearInterval(timer);
    timer = undefined;
    pause.disabled = true;
    play.disabled = reduced.matches || !!error?.textContent;
    play.title = reduced.matches ? "動きを抑える設定です。一歩進むを使えます" : "";
  }
  function show(i) {
    rows[index].removeAttribute("aria-current");
    index = i;
    const row = rows[i];
    dot.setAttribute("cx", row.dataset.x);
    dot.setAttribute("cy", row.dataset.y);
    row.setAttribute("aria-current", "step");
    box.querySelector("output").value = workspace
      ? i + " 歩目：x = " + row.cells[1].textContent + "、損失 = " + row.cells[2].textContent
      : row.textContent;
    step.disabled = i === rows.length - 1;
    if (step.disabled) stop();
  }
  function recalculate(percent) {
    const r = workspace ? percent / 100 : rate.valueAsNumber;
    const valid = r > 0 && r <= 1.5;
    if (error) error.textContent = valid ? "" : "学習率は 0 より大きく 1.5 以下にしてください。";
    stop();
    if (!valid) {
      step.disabled = true;
      return;
    }
    const values = Array.from(rows, (_, i) => start * (1 - 2*r) ** i);
    const scale = Math.max(...values.map(Math.abs)) || 1;
    const format = n => Number(n.toPrecision(6)).toString();
    rows.forEach((row, i) => {
      const x = values[i], u = x / scale;
      if (r === initialRate) {
        row.replaceChildren(...initial[i].cloneNode(true).childNodes);
        row.dataset.x = initial[i].dataset.x;
        row.dataset.y = initial[i].dataset.y;
      } else {
        if (workspace) {
          row.cells[1].textContent = format(x);
          row.cells[2].textContent = format(x*x);
        } else {
          row.textContent = i + " 歩目：x = " + format(x) + "、損失 = " + format(x*x);
        }
        row.dataset.x = 160 + 140*u;
        row.dataset.y = 164 - 144*u*u;
      }
      if (workspace) {
        marks[i].setAttribute("cx", row.dataset.x);
        marks[i].setAttribute("cy", row.dataset.y);
      }
    });
    if (workspace) {
      const [label, loss] = box.querySelectorAll("strong");
      box.querySelector(".minimum").textContent = format(-scale);
      box.querySelector(".maximum").textContent = format(scale);
      label.textContent = percent + "%";
      loss.textContent = rows[rows.length - 1].cells[2].textContent;
    }
    show(0);
  }
  if (workspace) {
    workspace.addEventListener("lesson-pause", stop);
    workspace.addEventListener("lesson-rate", e => recalculate(e.detail ?? Number(box.dataset.percent)));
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
  if (reset) reset.onclick = () => {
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
