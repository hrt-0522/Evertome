"use strict";
// One disposable worker per execution. The only imported programs are pinned by the site builder.
const base = "/lab-v1/";
const policy = __LAB_POLICY__;
let left = 32768;
function write(kind, value) {
  const text = String(value);
  if (text.length > left) throw Error("出力が 32,768 文字を超えました。");
  left -= text.length;
  postMessage({kind, text});
}

async function javascript(source, mock) {
  const {newQuickJSWASMModuleFromVariant} = await import(base + "index.mjs");
  const engine = await newQuickJSWASMModuleFromVariant({
    type: "sync",
    importFFI: async () => (await import(base + "ffi.mjs")).QuickJSFFI,
    importModuleLoader: async () => (await import(base + "emscripten-module.browser.mjs")).default
  });
  const vm = engine.newContext();
  vm.runtime.setMemoryLimit(16 << 20);
  const print = vm.newFunction("emit", (kind, message) =>
    write(vm.getString(kind), vm.getString(message)));
  vm.setProp(vm.global, "emit", print);
  print.dispose();
  const reply = vm.newString(mock);
  vm.setProp(vm.global, "reply", reply);
  reply.dispose();
  function run(code) {
    const result = vm.evalCode(code);
    if (result.error) {
      const message = vm.getProp(result.error, "message");
      throw Error(vm.getString(message));
    }
    result.value.dispose();
  }
  run(`((emit,reply)=>{delete globalThis.emit; delete globalThis.reply;globalThis.console={log:(...v)=>emit("out",v.join(" ")+"\\n"),error:(...v)=>emit("err",v.join(" ")+"\\n")};
    if(reply)globalThis.mock_api=()=>reply;
    for (const fn of [Function, (async()=>{}).constructor, (function*(){}).constructor, (async function*(){}).constructor])
      Object.defineProperty(fn.prototype,"constructor",{value:undefined});
    globalThis.eval=globalThis.Function=undefined;})(emit,reply);`);
  postMessage({kind:"ready"});
  run(source);
}

const sql = String.raw`
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("PRAGMA temp_store=MEMORY")
db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1000000)
db.set_authorizer(lambda op,*args: sqlite3.SQLITE_DENY if op in
    (sqlite3.SQLITE_ATTACH,sqlite3.SQLITE_DETACH,sqlite3.SQLITE_PRAGMA,sqlite3.SQLITE_CREATE_VTABLE)
    or (op==sqlite3.SQLITE_FUNCTION and args[1] in ("load_extension","readfile","writefile"))
    else sqlite3.SQLITE_OK)
statement = ""
for char in source + "\n;":
    statement += char
    if char == ";" and sqlite3.complete_statement(statement):
        cursor=db.execute(statement)
        if cursor.description:
            print(*(c[0] for c in cursor.description),sep=" | ")
            for row in cursor: print(*row,sep=" | ")
        statement=""
if statement.strip(): raise ValueError("SQL が完結していません")
`;

const python = String.raw`
import io, contextlib, traceback, sys, builtins, json, base64, types, importlib
class Stream:
    def __init__(self, kind): self.kind = kind
    def write(self, text):
        if text: emit(self.kind, text)
        return len(text)
    def flush(self): pass

def execute_lesson():
    # 標準のモジュールは、決めた名前だけを写して渡す
    allowed = {name: types.SimpleNamespace(**{k: getattr(importlib.import_module(name), k) for k in names})
               for name, names in EXPORTS.items()}
    allowed["sys"] = types.SimpleNamespace(stderr=sys.stderr)
    if "numpy" in packages:
        import numpy
        allowed["numpy"] = numpy
    if "matplotlib" in packages:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        allowed["matplotlib.pyplot"] = plt
        saved = set()
        def capture(fig, name, dpi=100):
            if len(pictures) >= 8 or not 1 <= dpi <= 200 or max(fig.get_size_inches()) * dpi > 2400:
                raise ValueError("図は8枚、各辺2400pxまでです")
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=dpi)
            if buf.tell()>2000000: raise ValueError("画像が大きすぎます")
            pictures.append([name,base64.b64encode(buf.getvalue()).decode("ascii")])
            saved.add(fig)
        def show():
            for i in plt.get_fignums():
                fig = plt.figure(i)
                if fig not in saved: capture(fig,f"figure-{i}.png")
        plt.show = show
    class Rewrite(ast.NodeTransformer):
        def visit_Import(self, node):
            return [ast.copy_location(ast.Assign([ast.Name(a.asname or a.name, ast.Store())],
                ast.Name("__module"+str(list(allowed).index(a.name)),ast.Load())),node)
                for a in node.names]
        def visit_ImportFrom(self, node):
            module = "__module"+str(list(allowed).index(node.module))
            return [ast.copy_location(ast.Assign([ast.Name(a.asname or a.name, ast.Store())],
                ast.Attribute(ast.Name(module,ast.Load()),a.name,ast.Load())),node)
                for a in node.names]
        def visit_Call(self,node):
            self.generic_visit(node)
            if isinstance(node.func,ast.Attribute) and node.func.attr=="savefig":
                node.args.insert(0,node.func.value)
                node.func=ast.Name("__capture",ast.Load())
            return node
    safe = "print abs len zip range float int str bool enumerate list tuple dict sum min max round sorted all any set frozenset reversed isinstance divmod map filter iter next ord chr repr hash object super pow __build_class__ Exception ValueError TypeError IndexError KeyError StopIteration ZeroDivisionError OverflowError RecursionError RuntimeError ArithmeticError LookupError NotImplementedError AssertionError".split()
    env = {"__builtins__":{k:getattr(builtins,k) for k in safe},"__name__":"lesson"}
    env.update({"__module"+str(i):v for i,v in enumerate(allowed.values())})
    if mock: env["mock_api"] = lambda *args,**kwargs: mock
    if "matplotlib" in packages:
        env["__capture"] = lambda obj,*a,**kw: capture(plt.gcf() if obj is plt else obj,*a,**kw)
    code = compile(ast.fix_missing_locations(Rewrite().visit(tree)), "lesson.py","exec")
    exec(code,env)
pictures=[]
failure=""
with contextlib.redirect_stdout(Stream("out")), contextlib.redirect_stderr(Stream("err")):
    try:
        if language=="sql": exec(sql)
        else: execute_lesson()
    except BaseException as e:
        failure="".join(traceback.format_exception_only(e))[:1500]
        for frame in traceback.extract_tb(e.__traceback__):
            if frame.filename=="lesson.py": failure=f"{frame.lineno} 行目  "+failure
json.dumps([failure,pictures])
`;

self.onmessage = async ({data:{source, language, mock=""}}) => {
  self.onmessage = null;
  try {
    if (typeof source !== "string" || source.length > 20000) throw Error("2万文字までです。");
    if (language === "js") await javascript(source, mock);
    else {
      importScripts(base + "pyodide.js");
      const py = await loadPyodide({indexURL: location.origin + base, jsglobals:Object.create(null)});
      for (const [key,value] of Object.entries({source, language, sql, mock, emit:write})) py.globals.set(key,value);
      py.runPython(policy);
      const packages = language === "sql" ? ["sqlite3"] :
        JSON.parse(py.runPython("import json\ntree, packages, names = inspect_source(source)\njson.dumps(packages)"));
      await py.loadPackage(packages);
      // No host networking during the Python execution phase.
      for (const key of ["fetch","XMLHttpRequest","WebSocket","EventSource","Worker","importScripts"])
        Object.defineProperty(self,key,{value:undefined});
      postMessage({kind:"ready"});
      const [failure,pictures] = JSON.parse(py.runPython(python));
      for (const [name,data] of pictures) {
        const bytes = Uint8Array.from(atob(data), c=>c.charCodeAt(0));
        postMessage({kind:"png",name,bytes},[bytes.buffer]);
      }
      if (failure) throw Error(failure);
    }
    postMessage({kind:"done"});
  } catch(e) {
    postMessage({kind:"error",text:String(e.message || e).slice(-1800)});
  }
};
