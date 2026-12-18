// 読者の文字列を JS として評価しない。値は整数だけで、名前はこの Map だけを引く。
const atom = "(-?(?:0|[1-9][0-9]{0,8})|[a-z][a-z0-9_]*)";
const expr = new RegExp("^" + atom + "(?: *([+*-]|//) *" + atom + ")?$");
const reserved = new Set(("and as assert async await break class continue def del elif else except " +
  "finally for from global if import in is lambda nonlocal not or pass raise return try while with yield print").split(" "));

self.onmessage = ({data}) => {
  const values = new Map();
  const value = token => values.has(token) ? values.get(token) : Number(token);
  let output = "";
  if (typeof data !== "string" || data.length > 2048) return postMessage("エラー");
  const lines = data.split("\n");
  let repeat = false;
  for (let i = 0; i < lines.length; i++) {
    let line = lines[i];
    if (line === "while True:" && i === lines.length - 2 && lines[i+1].startsWith("    ")) {
      repeat = true;
      line = lines[++i].slice(4);
    }
    if (repeat && line === "pass") { i -= 2; continue; }
    const assign = /^([a-z][a-z0-9_]*) *= *(.+)$/.exec(line);
    const show = /^print\((.+)\)$/.exec(line);
    if (!show && (!assign || repeat || reserved.has(assign[1]))) return postMessage("エラー");
    const match = expr.exec(show ? show[1] : assign[2]);
    if (!match) return postMessage("エラー");
    const a = value(match[1]), b = value(match[3]);
    let n = a;
    switch (match[2]) {
      case "+": n = a + b; break;
      case "-": n = a - b; break;
      case "*": n = a * b; break;
      case "//": n = Math.floor(a / b); break;
    }
    if (!Number.isSafeInteger(n) || Math.abs(n) > 999999999) return postMessage("エラー");
    if (show) {
      output += n + "\n";
      if (output.length > 1025) return postMessage("出力上限");
    } else values.set(assign[1], n);
    if (repeat) i -= 2;
  }
  postMessage(output.trimEnd());
};
