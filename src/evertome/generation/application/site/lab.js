(() => {
  "use strict";
  const script = document.currentScript;
  const workerUrl = new URL("lab-worker.js", script.src);
  let active;
  function node(parent, tag, text, cls) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text) el.textContent = text;
    parent.append(el);
    return el;
  }
  for (const lab of document.querySelectorAll(".lab[data-lang]")) {
    const block = lab.querySelector(".code-block");
    if (!block) continue;
    const original = block.querySelector("code").textContent;
    const language = lab.dataset.lang;
    const title = lab.dataset.file;
    const tools = node(lab, "div", "", "lab-tools");
    block.before(tools);
    const link = node(tools, "a", title);
    link.href = "#" + lab.id;
    const input = node(lab, "textarea");
    block.after(input);
    input.setAttribute("aria-label", title + " を編集");
    input.spellcheck = false;
    input.autocomplete = "off";
    input.autocapitalize = "off";
    input.wrap = "off";
    input.value = original;
    input.maxLength = 20000;
    input.rows = Math.min(22, original.split("\n").length + 1);
    input.hidden = true;
    const bar = node(lab,"div","","lab-actions");
    const state = node(lab, "div", "", "lab-state");
    state.setAttribute("role","status");
    const results = node(lab, "div", "", "lab-results");
    results.setAttribute("aria-label",title + " の実行結果");
    results.setAttribute("role","region");
    const note = node(lab,"small",
      (lab.dataset.mock ? "固定モックを使用。外部サービスには接続しません。 " : "") +
      (language === "js" ? "QuickJS" : language === "sql" ? "SQLite（メモリ内）" : "Python 3.12 ・ 数値計算用の制限あり") +
      "　初回実行時に必要な環境を取得します（最大約28 MB）。編集内容は保存されません。");
    results.after(note);
    lab.append(lab.querySelector("details"));
    if (location.hash === "#" + lab.id) {
      const folded = lab.closest("details");
      if (folded) folded.open = true;
    }
    function button(parent, label, fn) {
      const b = node(parent,"button",label);
      b.type = "button";
      b.onclick = fn;
      return b;
    }
    function mode(editing) {
      block.hidden = editing;
      input.hidden = !editing;
      edit.textContent = editing ? "読む" : "編集";
      edit.setAttribute("aria-pressed", String(editing));
      if (!editing) block.querySelector("code").textContent = input.value;
      else input.focus({preventScroll:true});
    }
    const edit = button(tools, "編集", () => mode(input.hidden));
    button(tools, "コピー", async () => {
      try {
        await navigator.clipboard.writeText(input.value);
        state.textContent = "コピーしました。";
      } catch {
        mode(true);
        input.select();
        state.textContent = "選択したコードをコピーしてください。";
      }
    });
    const run = button(bar, "▶ 実行", start);
    const stop = button(bar, "停止", () => cancel());
    stop.disabled = true;
    button(bar, "初期化", () => {
      cancel("");
      input.value = original;
      input.scrollTop = input.scrollLeft = 0;
      mode(false);
      results.replaceChildren();
      state.textContent = "掲載時のコードに戻しました。";
    });
    const shortcut = node(bar,"small","Ctrl / ⌘ + Enter");
    shortcut.setAttribute("aria-hidden","true");
    input.onkeydown = (e) => {
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        if (!run.disabled) start();
      }
    };
    input.oninput = () => {
      results.replaceChildren();
      state.textContent = "編集中";
    };
    let worker, timer, serial=0;
    function cancel(message="停止しました。") {
      serial++;
      clearTimeout(timer);
      worker?.terminate();
      worker = null;
      if (active === cancel) active = null;
      run.disabled = false;
      stop.disabled = true;
      input.readOnly = false;
      lab.removeAttribute("aria-busy");
      state.textContent = message;
    }
    function start() {
      active?.();
      active = cancel;
      const id = ++serial;
      results.replaceChildren();
      run.disabled = true;
      stop.disabled = false;
      input.readOnly = true;
      lab.setAttribute("aria-busy","true");
      state.textContent = "実行環境を準備しています…";
      let images = Promise.resolve();
      const fail = text => {
        if (serial !== id) return;
        node(results,"pre",text,"lab-error");
        cancel("実行できませんでした。");
        if (lab.querySelector("details")) lab.querySelector("details").open=true;
      };
      const limit = ms => {
        clearTimeout(timer);
        timer = setTimeout(()=>fail("制限時間を超えました。処理を小さくして試してください。"),ms);
      };
      limit(90000);
      try {
        worker = new Worker(workerUrl);
      } catch (e) {
        fail(e.message);
        return;
      }
      worker.onerror = (e) => fail(e.message || "この配布先では実行環境を読み込めません。");
      worker.onmessage = ({data:d}) => {
        if (id !== serial) return;
        if (d.kind === "ready") {
          limit(30000);
          state.textContent = "実行中…";
        } else if (d.kind === "out" || d.kind === "err") {
          const cls = "lab-" + d.kind;
          const target = results.lastElementChild?.className === cls ? results.lastElementChild : node(results,"pre","",cls);
          target.append(document.createTextNode(d.text));
        } else if (d.kind === "png") {
          const figure = node(results,"figure");
          const canvas = node(figure,"canvas");
          canvas.setAttribute("role","img");
          canvas.setAttribute("aria-label",title + " の出力 " + d.name);
          node(figure,"figcaption",d.name);
          images = images.then(async () => {
            const bitmap = await createImageBitmap(new Blob([d.bytes],{type:"image/png"}));
            canvas.width = bitmap.width;
            canvas.height = bitmap.height;
            canvas.getContext("2d").drawImage(bitmap,0,0);
            bitmap.close();
          }).catch(()=>fail("PNG を表示できません。"));
        } else if (d.kind === "error") fail(d.text);
        else if (d.kind === "done") images.then(()=>{
          if(id===serial) cancel(results.childElementCount ? "実行完了" : "実行完了（出力なし）");
        });
      };
      worker.postMessage({source:input.value,language,mock:lab.dataset.mock || ""});
    }
    lab.querySelector(".code-copy")?.remove();
    lab.classList.add("lab-enhanced");
  }
})();
