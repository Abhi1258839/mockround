# Runs inside the WebAssembly CPython. Reads {code, fn, params, returns, cases} on stdin.
import json
import sys
from collections import deque

PRELUDE = """
import bisect, collections, functools, heapq, itertools, math, operator, random, re, string, sys
from bisect import *
from collections import *
from functools import *
from heapq import *
from itertools import *
from math import inf
from typing import *
"""


class ListNode:
    def __init__(self, val=0, next=None):
        self.val, self.next = val, next


class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val, self.left, self.right = val, left, right


def to_list(values):
    head = None
    for v in reversed(values):
        head = ListNode(v, head)
    return head


def from_list(node):
    out = []
    while node is not None:
        out.append(node.val)
        node = node.next
        if len(out) > 10**6:
            raise ValueError("the returned linked list has a cycle")
    return out


def to_tree(values):
    if not values or values[0] is None:
        return None
    root = TreeNode(values[0])
    queue, i = deque([root]), 1
    while queue and i < len(values):
        node = queue.popleft()
        for side in ("left", "right"):
            if i < len(values):
                if values[i] is not None:
                    child = TreeNode(values[i])
                    setattr(node, side, child)
                    queue.append(child)
                i += 1
    return root


def from_tree(root):
    out, queue = [], deque([root] if root else [])
    while queue:
        node = queue.popleft()
        if node is None:
            out.append(None)
            continue
        out.append(node.val)
        queue.extend((node.left, node.right))
    while out and out[-1] is None:
        out.pop()
    return out


def emit(value):
    sys.__stdout__.write("\n\x01MR " + json.dumps(value) + "\n")
    sys.__stdout__.flush()


def line_of(e):
    tb, line = e.__traceback__, None
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == "solution.py":
            line = tb.tb_lineno
        tb = tb.tb_next
    return f" (line {line})" if line else ""


job = json.loads(sys.stdin.read())
sys.setrecursionlimit(10000)
try:
    code = compile(job["code"], "solution.py", "exec")
except SyntaxError as e:
    emit({"compile": f"line {e.lineno}: {e.msg}"})
    sys.exit(0)
prelude = compile(PRELUDE, "prelude", "exec")
encode = {"ListNode": to_list, "TreeNode": to_tree}
decode = {"ListNode": from_list, "TreeNode": from_tree}
emit({"begin": True})
for args in job["cases"]:
    try:
        # A fresh namespace per case, so global variables can't leak from one case to the next.
        ns = {"__name__": "solution", "ListNode": ListNode, "TreeNode": TreeNode}
        exec(prelude, ns)
        exec(code, ns)
        fn = ns.get(job["fn"])
        if fn is None and isinstance(ns.get("Solution"), type):
            fn = getattr(ns["Solution"](), job["fn"], None)
        if not callable(fn):
            emit({"compile": f"The function {job['fn']} isn't defined. Keep the given function name."})
            sys.exit(0)
        given = [encode.get(p["type"], lambda v: v)(args[p["name"]]) for p in job["params"]]
        result = decode.get(job["returns"], lambda v: v)(fn(*given))
        if isinstance(result, deque):
            result = list(result)
        json.dumps(result)
    except SystemExit:
        raise
    except BaseException as e:  # noqa: BLE001 - anything the submitted code raises is its result
        emit({"error": f"{type(e).__name__}: {e}"[:300] + line_of(e)})
    else:
        emit({"value": result})
