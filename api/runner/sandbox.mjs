// Shared pieces: the in-memory WASI host and the memory cap.
import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { ConsoleStdout, Directory, File, OpenFile, PreopenDirectory, WASI } from "@bjorn3/browser_wasi_shim";

export const MARK = "\u0001MR ";

/** Rewrite the module's own memory section so it can never grow past `maxPages` (64 KiB each). */
export function capMemory(bytes, maxPages) {
  const u8 = new Uint8Array(bytes);
  const leb = (pos) => {
    let v = 0, shift = 0, b;
    do { b = u8[pos++]; v += (b & 0x7f) * 2 ** shift; shift += 7; } while (b & 0x80);
    return [v, pos];
  };
  const enc = (n) => {
    const out = [];
    do { let b = n & 0x7f; n = Math.floor(n / 128); if (n) b |= 0x80; out.push(b); } while (n);
    return out;
  };
  for (let pos = 8; pos < u8.length; ) {
    const start = pos;
    const id = u8[pos];
    const [size, body] = leb(pos + 1);
    if (id === 5) {
      const [count, p] = leb(body);
      const flags = u8[p];
      if (count !== 1 || flags > 1) throw new Error("unexpected memory section");
      const [min] = leb(p + 1);
      const section = [1, 1, ...enc(min), ...enc(Math.max(min, maxPages))];
      const patched = [5, ...enc(section.length), ...section];
      const out = new Uint8Array(start + patched.length + (u8.length - body - size));
      out.set(u8.subarray(0, start));
      out.set(patched, start);
      out.set(u8.subarray(body + size), start + patched.length);
      return out;
    }
    pos = body + size;
  }
  throw new Error("no memory section");
}

/** Start a WASI program that sees only `files` (in memory). Calls onLine for each line it prints. */
export function runWasi(module, { args, stdin, root, onLine, maxOutput = 4_000_000 }) {
  const decoder = new TextDecoder();
  let pending = "", total = 0, stderr = "";
  const stdout = new ConsoleStdout((chunk) => {
    total += chunk.length;
    if (total > maxOutput) throw new Error("printed too much output");
    pending += decoder.decode(chunk, { stream: true });
    let nl;
    while ((nl = pending.indexOf("\n")) >= 0) {
      onLine(pending.slice(0, nl));
      pending = pending.slice(nl + 1);
    }
  });
  const err = new ConsoleStdout((chunk) => {
    if (stderr.length < 4000) stderr += new TextDecoder().decode(chunk);
  });
  const fds = [new OpenFile(new File(new TextEncoder().encode(stdin))), stdout, err];
  if (root) fds.push(new PreopenDirectory("/", root));
  const wasi = new WASI(args, [], fds, { debug: false });
  const instance = new WebAssembly.Instance(module, { wasi_snapshot_preview1: wasi.wasiImport });
  let error = null, code = 0;
  try {
    code = wasi.start(instance);
  } catch (e) {
    error = e;
  }
  if (pending) onLine(pending);
  return { code, error, stderr };
}

/** Unpack a small .tar.gz into in-memory WASI directories. */
export function untarToMemory(path) {
  const tar = gunzipSync(readFileSync(path));
  const root = new Map();
  const text = (a, b) => tar.subarray(a, b).toString("utf8").replace(/\0.*$/s, "");
  for (let p = 0; p + 512 <= tar.length && tar[p]; ) {
    const name = text(p, p + 100);
    const size = parseInt(text(p + 124, p + 136).trim() || "0", 8);
    const parts = name.split("/").filter((x) => x && x !== ".");
    const isDir = tar[p + 156] === 53;
    let dir = root;
    for (const part of isDir ? parts : parts.slice(0, -1)) {
      if (!dir.has(part)) dir.set(part, new Directory(new Map()));
      dir = dir.get(part).contents;
    }
    if (!isDir && parts.length) dir.set(parts.at(-1), new File(tar.subarray(p + 512, p + 512 + size)));
    p += 512 + Math.ceil(size / 512) * 512;
  }
  return root;
}
