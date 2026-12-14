"""Verification harness. Runs INSIDE the sandbox container (python:3.12-slim, no network).

Standard library only. Reads one job as JSON on stdin and prints one result as JSON on stdout.
Everything in the job (reference, brute force, generator, validator) is untrusted generated
code, which is why this file never runs on the host during a real verification.

Checks, in order:
  1. every source compiles and defines its function
  2. examples: reference output == brute-force output == the output the author claimed
  3. random cases: inputs from gen(rng, "small"/"medium") pass valid(), and reference == brute force
  4. tricky inputs: pass valid(), reference == brute force; their expected outputs are recorded
  5. max size: inputs from gen(rng, "max") pass valid() and the reference finishes in time
  6. types: every input and output matches the signature (ints fit 32 bits unless typed long)
"""

import copy
from collections import deque
import json
import math
import random
import signal
import sys
import time

HARNESS_VERSION = "1"


class ListNode:
    def __init__(self, val=0, next=None):  # noqa: A002 - matches the common definition
        self.val = val
        self.next = next


class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val = val
        self.left = left
        self.right = right


class CaseTimeout(Exception):
    pass


def _alarm(_signum, _frame):
    raise CaseTimeout()


def list_to_linked(values):
    head = None
    for v in reversed(values):
        head = ListNode(v, head)
    return head


def linked_to_list(node):
    out, steps = [], 0
    while node is not None:
        out.append(node.val)
        node = node.next
        steps += 1
        if steps > 10**6:
            raise ValueError("returned linked list has a cycle")
    return out


def list_to_tree(values):
    """Level order with None for missing children, e.g. [1, None, 2]."""
    if not values or values[0] is None:
        return None
    root = TreeNode(values[0])
    queue, i = deque([root]), 1
    while queue and i < len(values):
        node = queue.popleft()
        if i < len(values) and values[i] is not None:
            node.left = TreeNode(values[i])
            queue.append(node.left)
        i += 1
        if i < len(values) and values[i] is not None:
            node.right = TreeNode(values[i])
            queue.append(node.right)
        i += 1
    return root


def tree_to_list(root):
    if root is None:
        return []
    out, queue = [], deque([root])
    while queue:
        node = queue.popleft()
        if node is None:
            out.append(None)
            continue
        out.append(node.val)
        queue.append(node.left)
        queue.append(node.right)
    while out and out[-1] is None:
        out.pop()
    return out


INT32 = (-(2**31), 2**31 - 1)
INT64 = (-(2**63), 2**63 - 1)


def type_error(value, t, where):
    """Return a message if value doesn't match type t, else None."""

    def is_int(x):
        return isinstance(x, int) and not isinstance(x, bool)

    def check_scalar(x, s):
        if s in ("int", "long"):
            if not is_int(x):
                return f"{where}: expected {s}, got {type(x).__name__} {x!r}"
            lo, hi = INT32 if s == "int" else INT64
            if not lo <= x <= hi:
                return f"{where}: {x} does not fit in {s} (use long, or tighten the constraints)"
        elif s == "double":
            if not (is_int(x) or isinstance(x, float)) or (isinstance(x, float) and not math.isfinite(x)):
                return f"{where}: expected double, got {x!r}"
        elif s == "bool":
            if not isinstance(x, bool):
                return f"{where}: expected bool, got {x!r}"
        elif s == "string":
            if not isinstance(x, str):
                return f"{where}: expected string, got {x!r}"
        elif s == "char":
            if not (isinstance(x, str) and len(x) == 1):
                return f"{where}: expected a single character, got {x!r}"
        return None

    if t in ("ListNode",):
        t = "int[]"
    if t == "TreeNode":
        if not isinstance(value, list):
            return f"{where}: expected level-order list for TreeNode, got {value!r}"
        for x in value:
            if x is not None and (msg := check_scalar(x, "int")):
                return msg
        return None
    depth = t.count("[]")
    base = t.replace("[]", "")

    def walk(x, d):
        if d == 0:
            return check_scalar(x, base)
        if not isinstance(x, list):
            return f"{where}: expected {t}, got {type(x).__name__}"
        for y in x:
            if msg := walk(y, d - 1):
                return msg
        return None

    return walk(value, depth)


def to_call_args(sig, args):
    out = []
    for p in sig["params"]:
        v = copy.deepcopy(args[p["name"]])
        if p["type"] == "ListNode":
            v = list_to_linked(v)
        elif p["type"] == "TreeNode":
            v = list_to_tree(v)
        out.append(v)
    return out


def from_return(sig, value):
    if sig["returns"] == "ListNode":
        return linked_to_list(value)
    if sig["returns"] == "TreeNode":
        return tree_to_list(value)
    if isinstance(value, tuple):
        value = list(value)
    return json.loads(json.dumps(value))  # plain JSON: tuples -> lists, fails on sets/objects


def normalise(value, compare):
    if compare == "unordered" and isinstance(value, list):
        return sorted(value, key=lambda x: json.dumps(x, sort_keys=True))
    return value


def same(a, b, compare):
    if compare == "float":
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
            return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6)
        if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
            return all(same(x, y, compare) for x, y in zip(a, b))
        return a == b
    return json.dumps(normalise(a, compare), sort_keys=True) == json.dumps(normalise(b, compare), sort_keys=True)


def load(src, fn, label):
    ns = {"ListNode": ListNode, "TreeNode": TreeNode, "__name__": label}
    exec(compile(src, f"<{label}>", "exec"), ns)
    if not callable(ns.get(fn)):
        raise ValueError(f"{label} does not define {fn}")
    return ns[fn]


def short(x, limit=300):
    s = json.dumps(x)
    return s if len(s) <= limit else s[:limit] + "..."


def main():
    job = json.load(sys.stdin)
    sig = job["signature"]
    compare = job.get("compare", "exact")
    case_seconds = int(job.get("case_seconds", 5))
    failures = []
    result = {
        "ok": False, "random_cases": 0, "examples_checked": 0, "tricky_checked": 0, "max_size_ms": None,
        "failures": failures, "tricky_expected": [], "example_outputs": [], "harness_version": HARNESS_VERSION,
    }  # fmt: skip
    signal.signal(signal.SIGALRM, _alarm)

    def done():
        result["ok"] = not failures
        json.dump(result, sys.stdout)
        sys.stdout.write("\n")

    try:
        ref = load(job["reference"], sig["name"], "reference")
        brute = load(job["brute"], sig["name"], "brute_force")
        gen = load(job["gen"], "gen", "input_generator")
        valid = load(job["valid"], "valid", "input_validator")
    except Exception as e:  # noqa: BLE001 - report anything, the job is untrusted
        failures.append(f"could not load sources: {type(e).__name__}: {e}")
        return done()

    def run(fn, args, label):
        signal.alarm(case_seconds)
        try:
            return from_return(sig, fn(*to_call_args(sig, args)))
        finally:
            signal.alarm(0)

    def check_input(args, where):
        names = sorted(p["name"] for p in sig["params"])
        if not isinstance(args, dict) or sorted(args) != names:
            return f"{where}: args must be a dict with keys {names}, got {short(args)}"
        for p in sig["params"]:
            if msg := type_error(args[p["name"]], p["type"], f"{where} arg {p['name']}"):
                return msg
        try:
            if not valid(**copy.deepcopy(args)):
                return f"{where}: input breaks the constraints (valid() returned False): {short(args)}"
        except Exception as e:  # noqa: BLE001
            return f"{where}: valid() crashed: {type(e).__name__}: {e}"
        return None

    def compare_case(args, where, claimed=None, has_claim=False):
        """Run reference and brute force on args. Return the reference output or None on failure."""
        if msg := check_input(args, where):
            failures.append(msg)
            return None
        try:
            got = run(ref, args, "reference")
        except CaseTimeout:
            failures.append(f"{where}: reference took over {case_seconds}s on {short(args)}")
            return None
        except Exception as e:  # noqa: BLE001
            failures.append(f"{where}: reference crashed ({type(e).__name__}: {e}) on {short(args)}")
            return None
        try:
            want = run(brute, args, "brute_force")
        except CaseTimeout:
            failures.append(f"{where}: brute force took over {case_seconds}s on {short(args)} (make gen() smaller)")
            return None
        except Exception as e:  # noqa: BLE001
            failures.append(f"{where}: brute force crashed ({type(e).__name__}: {e}) on {short(args)}")
            return None
        if msg := type_error(got, sig["returns"], f"{where} reference output"):
            failures.append(msg)
            return None
        if not same(got, want, compare):
            failures.append(f"{where}: reference {short(got)} != brute force {short(want)} on {short(args)}")
            return None
        if has_claim and not same(got, claimed, compare):
            failures.append(f"{where}: statement says {short(claimed)} but the reference gives {short(got)} on {short(args)}")
            return None
        return got

    # 2. examples
    for i, ex in enumerate(job["examples"]):
        out = compare_case(ex["args"], f"example {i + 1}", ex.get("output"), True)
        result["example_outputs"].append(out)
        result["examples_checked"] += 1

    # 3. random cases
    rng = random.Random(job.get("seed", 1))
    total = int(job.get("random_cases", 300))
    shown = 0
    for i in range(total):
        size = "small" if i < total * 0.8 else "medium"
        try:
            args = gen(rng, size)
        except Exception as e:  # noqa: BLE001
            failures.append(f"gen(rng, {size!r}) crashed: {type(e).__name__}: {e}")
            break
        before = len(failures)
        compare_case(args, f"random case {i + 1} ({size})")
        result["random_cases"] += 1
        if len(failures) > before:
            shown += 1
            if shown >= 3:  # three counterexamples are plenty
                break

    # 4. tricky inputs
    seen = set()
    for i, args in enumerate(job["tricky"]):
        key = json.dumps(args, sort_keys=True)
        if key in seen:
            failures.append(f"tricky input {i + 1} duplicates an earlier one")
        seen.add(key)
        result["tricky_expected"].append(compare_case(args, f"tricky input {i + 1}"))
        result["tricky_checked"] += 1

    # 5. max size: reference only (brute force would be too slow), within a time budget
    max_ms = float(job.get("max_ms", 4000))
    worst = 0.0
    for i in range(int(job.get("max_runs", 2))):
        try:
            args = gen(rng, "max")
        except Exception as e:  # noqa: BLE001
            failures.append(f"gen(rng, 'max') crashed: {type(e).__name__}: {e}")
            break
        if msg := check_input(args, f"max-size case {i + 1}"):
            failures.append(msg)
            break
        start = time.perf_counter()
        try:
            out = run(ref, args, "reference")
        except CaseTimeout:
            failures.append(f"max-size case {i + 1}: reference took over {case_seconds}s, so it isn't optimal enough")
            break
        except Exception as e:  # noqa: BLE001
            failures.append(f"max-size case {i + 1}: reference crashed: {type(e).__name__}: {e}")
            break
        ms = (time.perf_counter() - start) * 1000
        worst = max(worst, ms)
        if msg := type_error(out, sig["returns"], f"max-size case {i + 1} output"):
            failures.append(msg)
            break
    result["max_size_ms"] = round(worst, 1)
    if worst > max_ms:
        failures.append(f"reference took {worst:.0f} ms on a max-size input (limit {max_ms:.0f} ms)")
    return done()


if __name__ == "__main__":
    main()
