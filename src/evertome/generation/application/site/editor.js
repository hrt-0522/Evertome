for (const box of document.querySelectorAll(".lesson-editor")) {
  const [run, stop, reset] = box.querySelectorAll("button");
  const code = box.querySelector("textarea");
  const output = box.querySelector("output");
  const workspace = box.closest(".lesson-workspace");
  const initial = output.value;
  let worker, timer;
  function finish(text) {
    worker?.terminate();
    worker = null;
    clearTimeout(timer);
    output.value = text;
    stop.disabled = true;
    run.disabled = false;
    code.readOnly = false;
  }
  function result(text) {
    if (!workspace) return finish(text);
    if (!/^[1-9][0-9]{0,2}$/.test(text) || Number(text) > 150) {
      return finish("エラー：1〜150 の整数をひとつ出力してください。図は変更していません。");
    }
    const expected = workspace.querySelector(".lesson-gradient").dataset.percent;
    if (code.value === code.defaultValue && text !== expected) {
      return finish("初期例の出力と学習率が不一致です。図は変更していません。");
    }
    workspace.dispatchEvent(new CustomEvent("lesson-rate", {detail: Number(text)}));
    finish("実行結果　" + text + "%");
  }
  if (!window.Worker) continue;
  code.readOnly = false;
  run.parentElement.hidden = false;
  run.onclick = () => {
    workspace?.dispatchEvent(new Event("lesson-pause"));
    try {
      const job = new Worker("../assets/python-int.js");
      worker = job;
      run.disabled = true;
      stop.disabled = false;
      code.readOnly = true;
      output.value = "実行中";
      job.onmessage = e => { if (worker === job) result(e.data); };
      job.onerror = () => { if (worker === job) finish("エラー"); };
      timer = setTimeout(() => { if (worker === job) finish("時間切れ"); }, 1000);
      job.postMessage(code.value);
    } catch { finish("実行できません"); }
  };
  stop.onclick = () => finish("停止しました");
  reset.onclick = () => {
    finish(initial);
    code.value = code.defaultValue;
    workspace?.dispatchEvent(new CustomEvent("lesson-rate", {detail: null}));
  };
  addEventListener("pagehide", () => { if (worker) finish("停止しました"); });
}
