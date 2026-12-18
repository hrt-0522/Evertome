for (const box of document.querySelectorAll(".lesson-gradient")) {
  const [play, pause, step, reset] = box.querySelectorAll("button");
  const rows = box.querySelectorAll("li");
  const dot = box.querySelector("circle");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let timer, index = 0;
  function stop() {
    clearInterval(timer);
    timer = undefined;
    pause.disabled = true;
    play.disabled = reduced.matches;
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
  play.onclick = () => {
    if (step.disabled) show(0);
    play.disabled = true;
    pause.disabled = false;
    timer = setInterval(() => show(index + 1), 750);
  };
  pause.onclick = stop;
  step.onclick = () => { stop(); show(index + 1); };
  reset.onclick = () => { stop(); show(0); };
  reduced.addEventListener("change", stop);
  addEventListener("pagehide", stop);
  stop();
  play.parentElement.hidden = false;
}
