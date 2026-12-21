for (const box of document.querySelectorAll(".lesson-editor")) {
  const [run, stop, reset] = box.querySelectorAll("button");
  const code = box.querySelector("textarea");
  const output = box.querySelector("output");
  let worker, timer;
  function finish(text) {
    worker?.terminate();
    worker = null;
    clearTimeout(timer);
    output.value = text;
    stop.disabled = true;
    run.disabled = false;
  }
  if (!window.Worker) continue;
  run.parentElement.hidden = false;
  run.onclick = () => {
    try {
      const job = new Worker("../assets/python-int.js");
      worker = job;
      run.disabled = true;
      stop.disabled = false;
      output.value = "実行中";
      job.onmessage = e => { if (worker === job) finish(e.data); };
      job.onerror = () => { if (worker === job) finish("エラー"); };
      timer = setTimeout(() => finish("時間切れ"), 1000);
      job.postMessage(code.value);
    } catch { finish("実行できません"); }
  };
  stop.onclick = () => finish("停止しました");
  reset.onclick = () => { finish(""); code.value = code.defaultValue; };
  addEventListener("pagehide", () => finish(""));
}
