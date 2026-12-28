"""検査用 Chromium。外のページは開かず、組み立てと同じ Worker だけを実行する。"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from playwright.sync_api import Route, sync_playwright

from evertome.generation.adapters.rendering.lab_runtime import LOCK, lab_file

ROOT = "https://lesson.invalid/"
RUN = """({source, language, mock}) => new Promise(resolve => {
  const w = new Worker('/lab-worker.js');
  let out="", err="", png=[], timer;
  function finish(error) {
    clearTimeout(timer);
    w.terminate();
    resolve({out,err,png,error});
  }
  function limit(ms) {
    clearTimeout(timer);
    timer=setTimeout(()=>finish("制限時間超過"), ms);
  }
  limit(90000);
  w.onerror=e=>finish(e.message || "Worker が開けません");
  w.onmessage=({data:d})=>{
    if (d.kind==="ready") limit(30000);
    if (d.kind==="out") out+=d.text;
    if (d.kind==="err") err+=d.text;
    if (d.kind==="png") png.push([d.name,d.bytes]);
    if (d.kind==="error") finish(d.text);
    if (d.kind==="done") {
      clearTimeout(timer);
      const images=png;
      png=[];
      (async()=>{
        for (const [name,bytes] of images) {
          const bitmap=await createImageBitmap(new Blob([bytes],{type:"image/png"}));
          const canvas=new OffscreenCanvas(96,96);
          const ctx=canvas.getContext("2d");
          ctx.drawImage(bitmap,0,0,96,96);
          const pixels=new Uint32Array(ctx.getImageData(0,0,96,96).data.buffer);
          if (new Set(pixels).size < 2) throw Error(name+" が単色です");
          png.push(name);
          bitmap.close();
        }
        finish("");
      })().catch(e=>finish(String(e)));
    }
  };
  w.postMessage({source,language,mock});
})"""


def assets(offline: bool) -> dict[str, bytes]:
    with ThreadPoolExecutor(max_workers=5) as pool:
        return dict(zip(LOCK, pool.map(lambda name: lab_file(name, offline), LOCK), strict=True))


def check(job: dict[str, Any]) -> list[str]:
    files = assets(job["offline"])
    errors = []

    def respond(route: Route) -> None:
        url = route.request.url
        name = url.removeprefix(ROOT + "lab-v1/")
        if url == ROOT:
            route.fulfill(
                body="<!doctype html>",
                content_type="text/html",
                headers={"Content-Security-Policy": "default-src 'self'"},
            )
        elif url == ROOT + "lab-worker.js":
            route.fulfill(
                body=job["worker"],
                content_type="application/javascript",
                headers={
                    "Content-Security-Policy": (
                        "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; "
                        "connect-src 'self'; worker-src 'none'"
                    )
                },
            )
        elif name in files:
            mime = {
                ".js": "application/javascript",
                ".mjs": "application/javascript",
                ".wasm": "application/wasm",
                ".json": "application/json",
            }.get(Path(name).suffix, "application/octet-stream")
            route.fulfill(body=files[name], content_type=mime)
        else:
            route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(service_workers="block")
        page.context.route("**/*", respond)
        page.goto(ROOT)
        for spec in job["examples"]:
            result = page.evaluate(RUN, spec)
            if result["error"]:
                errors.append(f"{spec['file']} 実行失敗 {result['error'][-500:]}")
            elif (
                result["out"].rstrip("\n") != spec["stdout"].rstrip("\n")
                or result["png"] != spec["figures"]
            ):
                errors.append(
                    f"{spec['file']} 出力または図が設計と不一致。実測 "
                    f"{result['out'][:600]} 図 {result['png']}"
                    "。浮動小数点は途中で丸めず、表示時に桁数を指定し、"
                    "末尾のゼロ・改行も stdout に合わせる。計算式と図の順序も再検算する"
                )
        browser.close()
    return errors


if __name__ == "__main__":
    try:
        print(json.dumps(check(json.load(sys.stdin))))
    except (OSError, ValueError) as exc:
        print(json.dumps([str(exc)]))
