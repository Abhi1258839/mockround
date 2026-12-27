// Runs cases one after another and reports each result as it finishes. The parent kills this
// thread if a case takes too long, then starts a new one from the next case.
import { readFileSync } from "node:fs";
import { parentPort, workerData } from "node:worker_threads";
import { File } from "@bjorn3/browser_wasi_shim";
import { QuickJS } from "quickjs-wasi";
import { cppStdin } from "./cpp.mjs";
import { MARK, runWasi, untarToMemory } from "./sandbox.mjs";

const { job, module, from, paths } = workerData;
const send = (m) => parentPort.postMessage(m);

function crash(e) {
  const m = String(e?.message ?? e);
  if (/call stack|stack overflow/i.test(m)) return "stack overflow (recursion too deep)";
  if (/out of bounds/.test(m)) return "invalid memory access";
  if (/unreachable/.test(m)) return "crashed (out-of-range index, abort, or running out of memory)";
  return m.slice(0, 200);
}

function cpp() {
  for (let i = from; i < job.cases.length; i++) {
    let got;
    const { error, code } = runWasi(module, {
      args: ["solution"], stdin: cppStdin(job, job.cases[i]),
      onLine: (l) => { if (l.startsWith(MARK)) got = l.slice(MARK.length); },
    });
    if (error || got === undefined) send({ i, error: error ? crash(error) : `exited early (code ${code})` });
    else send({ i, value: JSON.parse(got) });
  }
}

function python() {
  const root = untarToMemory(paths.pythonLib);
  root.set("harness.py", new File(readFileSync(paths.pythonHarness)));
  let i = from;
  const { error, code, stderr } = runWasi(module, {
    args: ["python", "-S", "-B", "/harness.py"], root,
    stdin: JSON.stringify({ ...job, cases: job.cases.slice(from) }),
    onLine: (l) => {
      if (!l.startsWith(MARK)) return;
      const m = JSON.parse(l.slice(MARK.length));
      if (m.begin) send({ begin: true });
      else if ("compile" in m) send({ compile: m.compile });
      else send({ i: i++, ...m });
    },
  });
  if (i < job.cases.length && (error || code)) send({ i, error: error ? crash(error) : `exited early (code ${code})`, stderr, died: true });
}

async function javascript() {
  const prelude = readFileSync(paths.jsHarness, "utf8");
  for (let i = from; i < job.cases.length; i++) {
    const vm = await QuickJS.create({ wasm: module, memoryLimit: 256 * 1024 * 1024 });
    try {
      vm.evalCode(prelude).dispose();
      const given = job.params.map((p) => {
        const v = JSON.stringify(job.cases[i][p.name]);
        return p.type === "ListNode" || p.type === "TreeNode" ? `__mr.in.${p.type}(${v})` : v;
      });
      try {
        vm.evalCode(job.code, "solution.js").dispose();
      } catch (e) {
        if (e?.name === "SyntaxError" || /SyntaxError/.test(String(e))) return send({ compile: String(e?.message ?? e).slice(0, 300) });
        throw e;
      }
      const has = vm.evalCode(`typeof ${job.fn} === "function" ? 1 : typeof Solution === "function" ? 2 : 0`).consume((h) => h.toNumber());
      if (!has) return send({ compile: `The function ${job.fn} isn't defined. Keep the given function name.` });
      const call = `${has === 2 ? "new Solution()." : ""}${job.fn}(${given.join(",")})`;
      const out = job.returns === "ListNode" || job.returns === "TreeNode" ? `__mr.out.${job.returns}(${call})` : `__mr.plain(${call})`;
      const text = vm.evalCode(`String(JSON.stringify(${out}))`).consume((h) => h.toString());
      if (text === "undefined") send({ i, error: "returned nothing" });
      else send({ i, value: JSON.parse(text) });
    } catch (e) {
      send({ i, error: crash(e) });
    } finally {
      try { vm.dispose(); } catch { /* a crashed VM can't always be disposed */ }
    }
  }
}

send({ ready: true });
await { cpp, python, javascript }[job.language]();
send({ done: true });
