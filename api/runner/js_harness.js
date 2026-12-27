var console = { log() {}, error() {}, warn() {}, info() {}, debug() {} };
var module = { exports: {} };
function ListNode(val, next) { this.val = val === undefined ? 0 : val; this.next = next === undefined ? null : next; }
function TreeNode(val, left, right) {
  this.val = val === undefined ? 0 : val;
  this.left = left === undefined ? null : left;
  this.right = right === undefined ? null : right;
}
var __mr = {
  in: {
    ListNode(v) { let h = null; for (let i = v.length - 1; i >= 0; i--) h = new ListNode(v[i], h); return h; },
    TreeNode(v) {
      if (!v.length || v[0] === null) return null;
      const nodes = v.map((x) => (x === null ? null : new TreeNode(x)));
      let c = 1;
      for (const n of nodes) if (n) { if (c < v.length) n.left = nodes[c++]; if (c < v.length) n.right = nodes[c++]; }
      return nodes[0];
    },
  },
  out: {
    ListNode(h) { const o = []; for (; h; h = h.next) { o.push(h.val); if (o.length > 1e6) throw new Error("the returned linked list has a cycle"); } return o; },
    TreeNode(r) {
      const o = [], q = r ? [r] : [];
      for (let i = 0; i < q.length; i++) { const n = q[i]; if (!n) { o.push(null); continue; } o.push(n.val); q.push(n.left, n.right); }
      while (o.length && o[o.length - 1] === null) o.pop();
      return o;
    },
  },
  plain(v) { return typeof v === "bigint" ? Number(v) : ArrayBuffer.isView(v) ? Array.from(v) : v; },
};
