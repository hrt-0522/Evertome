// 本のページのコードブロックの「コピー」のボタン（ボタンはページを組むときに pages.py が置く）。
// 押すとコードを写し、少しのあいだ「コピーしました」と出す。
(() => {
  const DONE_MILLISECONDS = 2000;

  function fallbackCopy(text) {
    // クリップボードの API が使えないとき（古いブラウザなど）
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const copied = document.execCommand("copy");
    area.remove();
    return copied ? Promise.resolve() : Promise.reject(new Error("copy failed"));
  }

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).catch(() => fallbackCopy(text));
    }
    return fallbackCopy(text);
  }

  function show(button, label) {
    button.textContent = label;
    window.clearTimeout(button.resetTimer);
    button.resetTimer = window.setTimeout(() => {
      button.textContent = "コピー";
    }, DONE_MILLISECONDS);
  }

  document.addEventListener("click", (event) => {
    const button = event.target.closest(".code-copy");
    if (!button) return;
    const block = button.closest(".code-block");
    const pre = block && block.querySelector("pre");
    if (!pre) return;
    const text = pre.innerText.replace(/\n$/, "");
    copyText(text).then(
      () => show(button, "コピーしました"),
      () => show(button, "コピーできませんでした"),
    );
  });
})();
