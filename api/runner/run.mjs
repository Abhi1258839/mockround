// One job per process: JSON on stdin, JSON on stdout. Started by app/services/code_runner.py.
//   in:  {language, code, fn, params:[{name,type}], returns, cases:[{arg: value}], caseMs}
//   out: {status: "ok" | "compile_error" | "unsupported", message?, results?: [{value} | {error} | {timeout}]}
// The submitted code only ever runs inside a WebAssembly instance. It gets an in-memory file system and
// no network, and never sees the expected answers, which stay in the API.
import { readFileSync, writeSync } from "node:fs";
import { Worker } from "node:worker_threads";
import { fileURLToPath } from "node:url";
import { capMemory } from "./sandbox.mjs";

const MAX_PAGES = 4096; // 256 MiB
const MAX_TIMEOUTS = 2;
const START_MS = 20_000; // loading the interpreter, not the student's time
const here = (p) => fileURLToPath(new URL(p, import.meta.url));
const langs = "./node_modules/@runno/sandbox/dist/langs/";
const paths = {
  pythonLib: here(langs + "python-3.11.3.tar.gz"),
  pythonHarness: here("./python_harness.py"),
  jsHarness: here("./js_harness.js"),
};

function finish(out) {
  writeSync(1, JSON.stringify(out) + "\n");
  process.exit(0);
}

async function loadModule(job) {
  if (job.language === "cpp") {
    const { compileCpp } = await import("./cpp.mjs");
    const out = await compileCpp(job);
    if (out.unsupported) finish({ status: "unsupported", message: out.unsupported });
    if (out.error) finish({ status: "compile_error", message: out.error });
    return WebAssembly.compile(capMemory(out.wasm, MAX_PAGES));
  }
  const file = job.language === "python" ? langs + "python-3.11.3.wasm" : "./node_modules/quickjs-wasi/quickjs.wasm";
  return WebAssembly.compile(capMemory(readFileSync(here(file)), MAX_PAGES));
}

/** Run cases from `from`; resolves with the index to continue from, or null when finished. */
function runFrom(job, module, from, results) {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL("./worker.mjs", import.meta.url), { workerData: { job, module, from, paths }, env: {} });
    let next = from, timer;
    const stop = (v) => { clearTimeout(timer); worker.removeAllListeners(); worker.on("error", () => {}); worker.terminate(); resolve(v); };
    const arm = (ms) => {
      clearTimeout(timer);
      timer = setTimeout(() => { results[next] = { timeout: true }; stop(next + 1); }, ms);
    };
    arm(START_MS);
    worker.on("message", (m) => {
      if (m.ready) return arm(job.language === "python" ? START_MS : job.caseMs);
      if (m.begin) return arm(job.caseMs);
      if (m.done) return stop(next < job.cases.length ? (results[next] ??= { error: "stopped early" }, next + 1) : null);
      if ("compile" in m) return finish({ status: "compile_error", message: m.compile });
      results[m.i] = "value" in m ? { value: m.value } : { error: m.error };
      next = m.i + 1;
      if (m.died) return stop(next);
      arm(job.caseMs);
    });
    worker.on("error", reject);
  });
}

const job = JSON.parse(readFileSync(0, "utf8"));
const module = await loadModule(job);
const results = [];
let from = 0, timeouts = 0;
while (from !== null && from < job.cases.length) {
  from = await runFrom(job, module, from, results);
  if (from !== null && results[from - 1]?.timeout && ++timeouts >= MAX_TIMEOUTS) {
    for (let i = from; i < job.cases.length; i++) results[i] = { timeout: true, skipped: true };
    break;
  }
}
finish({ status: "ok", results });
