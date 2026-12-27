// C++: wrap the student's function, compile it to WebAssembly with clang (itself WebAssembly).
import { runLLVM } from "@yowasp/clang";

const HEADERS = `algorithm array bit bitset cassert cctype cfloat climits cmath compare concepts cstddef cstdint cstdio
cstdlib cstring deque forward_list functional initializer_list iomanip iostream iterator limits list map memory numbers
numeric optional queue random ranges set span sstream stack string string_view tuple type_traits unordered_map
unordered_set utility variant vector`.split(/\s+/).map((h) => `#include <${h}>`).join("\n") + "\n";

const BASE = { int: "int", long: "long long", double: "double", bool: "bool", string: "string", char: "char",
  ListNode: "ListNode*", TreeNode: "TreeNode*" };

function cppType(t) {
  const depth = (t.match(/\[\]/g) ?? []).length;
  let out = BASE[t.replaceAll("[]", "")];
  if (!out) throw new Error(`unsupported type ${t}`);
  for (let i = 0; i < depth; i++) out = `vector<${out}>`;
  return out;
}

// Helpers come before the student's code, so macros like "#define int long long" can't break them.
const HELPERS = `
namespace mr__ {
inline void rd(int& v) { std::cin >> v; }
inline void rd(long long& v) { std::cin >> v; }
inline void rd(double& v) { std::cin >> v; }
inline void rd(bool& v) { int x; std::cin >> x; v = x; }
inline void rd(std::string& v) { size_t n; std::cin >> n; std::cin.get(); v.resize(n); std::cin.read(v.data(), n); }
inline void rd(char& v) { std::string s; rd(s); v = s.empty() ? 0 : s[0]; }
template <class T> void rd(std::vector<T>& v) {
  size_t n; std::cin >> n; v.clear(); v.reserve(n);
  for (size_t i = 0; i < n; i++) { T x{}; rd(x); v.push_back(x); }
}
inline void wr(std::string& o, const std::string& s) {
  o += '"';
  for (unsigned char c : s) {
    if (c == '"' || c == '\\\\') { o += '\\\\'; o += c; }
    else if (c < 32) { char b[8]; snprintf(b, 8, "\\\\u%04x", c); o += b; }
    else o += c;
  }
  o += '"';
}
inline void wr(std::string& o, char c) { wr(o, std::string(1, c)); }
inline void wr(std::string& o, bool b) { o += b ? "true" : "false"; }
inline void wr(std::string& o, double d) { char b[40]; snprintf(b, 40, "%.17g", d); o += std::isfinite(d) ? b : "null"; }
template <class T> requires std::is_integral_v<T> void wr(std::string& o, T v) { o += std::to_string(v); }
template <class T> void wr(std::string& o, const std::vector<T>& v) {
  o += '[';
  for (size_t i = 0; i < v.size(); i++) { if (i) o += ", "; T x = v[i]; wr(o, x); }
  o += ']';
}
}
`;

const LIST_DEF = `struct ListNode { int val; ListNode* next;
  ListNode() : val(0), next(nullptr) {} ListNode(int x) : val(x), next(nullptr) {}
  ListNode(int x, ListNode* n) : val(x), next(n) {} };\n`;
const TREE_DEF = `struct TreeNode { int val; TreeNode* left; TreeNode* right;
  TreeNode() : val(0), left(nullptr), right(nullptr) {} TreeNode(int x) : val(x), left(nullptr), right(nullptr) {}
  TreeNode(int x, TreeNode* l, TreeNode* r) : val(x), left(l), right(r) {} };\n`;
const LIST_IO = `
namespace mr__ {
inline void rd(ListNode*& h) {
  std::vector<int> v; rd(v); h = nullptr;
  for (size_t i = v.size(); i-- > 0;) { auto* n = (ListNode*)calloc(1, sizeof(ListNode)); n->val = v[i]; n->next = h; h = n; }
}
inline void wr(std::string& o, ListNode* h) {
  std::vector<int> v;
  for (; h; h = h->next) { v.push_back(h->val); if (v.size() > 1000000) abort(); }
  wr(o, v);
}
}
`;
const TREE_IO = `
namespace mr__ {
inline void rd(TreeNode*& root) {
  size_t n; std::cin >> n; std::vector<TreeNode*> v(n);
  for (auto& x : v) { std::string s; std::cin >> s; x = nullptr;
    if (s != "#") { x = (TreeNode*)calloc(1, sizeof(TreeNode)); x->val = std::stoi(s); } }
  root = n ? v[0] : nullptr;
  size_t child = 1;
  for (size_t i = 0; i < n && child < n; i++) if (v[i]) {
    v[i]->left = v[child++];
    if (child < n) v[i]->right = v[child++];
  }
}
inline void wr(std::string& o, TreeNode* root) {
  std::vector<std::string> out; std::deque<TreeNode*> q;
  if (root) q.push_back(root);
  while (!q.empty()) { auto* n = q.front(); q.pop_front();
    if (!n) { out.push_back("null"); continue; }
    out.push_back(std::to_string(n->val)); q.push_back(n->left); q.push_back(n->right);
    if (out.size() > 1000000) abort(); }
  while (!out.empty() && out.back() == "null") out.pop_back();
  o += '[';
  for (size_t i = 0; i < out.size(); i++) { if (i) o += ", "; o += out[i]; }
  o += ']';
}
}
`;

/** `long` is 32-bit here but 64-bit on the judges students know, so widen it. */
function widenLong(code) {
  return code
    .replace(/\blong\s+long\b/g, "long\u0000long")
    .replace(/\blong\b(?!\u0000)(?!\s+double\b)/g, (m, at, s) => (s[at - 1] === "\u0000" ? m : "long long"))
    .replaceAll("\u0000", " ")
    .replace(/\b(\d+)[lL]\b/g, "$1LL")
    .replace(/\bLONG_(MAX|MIN)\b/g, "LLONG_$1");
}

function source(job, code) {
  const types = [...job.params.map((p) => p.type), job.returns];
  const uses = (n) => types.includes(n);
  const defines = (n) => new RegExp(`\\bstruct\\s+${n}\\s*\\{`).test(code.replace(/\/\/.*$/gm, ""));
  const inClass = /\b(class|struct)\s+Solution\b/.test(code);
  return (
    "#include <bits/stdc++.h>\n" + HELPERS + "using namespace std;\n" +
    (uses("ListNode") && !defines("ListNode") ? LIST_DEF : "") +
    (uses("TreeNode") && !defines("TreeNode") ? TREE_DEF : "") +
    `#define main student_main\n#line 1 "solution.cpp"\n${code}\n#undef main\n#line 1 "harness.cpp"\n` +
    (uses("ListNode") ? LIST_IO : "") + (uses("TreeNode") ? TREE_IO : "") +
    "signed main() {\n" +
    job.params.map((p, i) => `  ${cppType(p.type)} a${i}{}; mr__::rd(a${i});\n`).join("") +
    `  ${cppType(job.returns)} r = ${inClass ? "Solution()." : ""}${job.fn}(${job.params.map((_, i) => `a${i}`).join(", ")});\n` +
    `  std::string o; mr__::wr(o, r);\n  printf("\\n\\x01MR %s\\n", o.c_str()); fflush(stdout);\n}\n`
  );
}

export function cppStdin(job, args) {
  const enc = (t, v) => {
    if (t === "TreeNode") return [v.length, ...v.map((x) => (x === null ? "#" : x))].join(" ");
    if (t === "ListNode") t = "int[]";
    if (t.endsWith("[]")) return [v.length, ...v.map((x) => enc(t.slice(0, -2), x))].join(" ");
    if (t === "bool") return v ? "1" : "0";
    if (t === "string" || t === "char") return `${Buffer.byteLength(v)} ${v}`;
    return String(v);
  };
  return job.params.map((p) => enc(p.type, args[p.name])).join("\n") + "\n";
}

async function build(src) {
  let log = "";
  const opts = { fetchProgress: () => {}, stdout: null, stderr: (b) => { if (b) log += Buffer.from(b).toString(); } };
  try {
    let files = await runLLVM(
      ["clang++", "-O1", "-std=c++20", "-fno-exceptions", "-w", "-ferror-limit=5", "-fno-caret-diagnostics",
        "-D_LIBCPP_HARDENING_MODE=_LIBCPP_HARDENING_MODE_FAST", "-I.", "-c", "main.cpp", "-o", "main.o"],
      { "main.cpp": src, bits: { "stdc++.h": HEADERS } }, opts);
    const lib = "/usr/lib/wasm32-wasip1";
    files = await runLLVM(
      ["wasm-ld", "-m", "wasm32", "-z", "stack-size=8388608", "--stack-first", `-L${lib}`, `${lib}/crt1-command.o`, "main.o",
        "-lc++", "-lc++abi", "-lc", "/usr/lib/wasm32-unknown-wasip1/libclang_rt.builtins.a", "-o", "main.wasm"],
      files, opts);
    return { wasm: files["main.wasm"] };
  } catch (e) {
    if (e?.code === undefined || !log) throw e; // the toolchain itself broke, not the student's code
    return { log };
  }
}

/** Returns {wasm} or {error} (the student's compile error) or {unsupported}. */
export async function compileCpp(job) {
  const widened = widenLong(job.code);
  let out = await build(source(job, widened));
  if (out.log && widened !== job.code) out = await build(source(job, job.code));
  if (out.wasm) return out;
  if (/exceptions disabled|file not found/.test(out.log)) return { unsupported: out.log.slice(0, 500) };
  const lines = out.log.split("\n").filter((l) => /error:/.test(l));
  const own = lines.filter((l) => l.startsWith("solution.cpp"));
  if (!own.length && lines.some((l) => l.includes(job.fn)))
    return { error: `The harness couldn't call ${job.fn}(...). Keep the given function name, parameters and return type.` };
  return { error: (own.length ? own : lines).slice(0, 3).join("\n").replace(/solution\.cpp:(\d+):\d+: (fatal )?error:/g, "line $1:") };
}
