"""Starter code for the editor and human-readable example text, derived from a typed signature.

Deriving these (instead of asking the LLM to write them) means the C++, Java, Python and
JavaScript signatures always agree with each other and with the tests.
"""

from __future__ import annotations

import json
from typing import Any

from .schema import Signature

LANGUAGES = ("cpp", "java", "python", "javascript")

_CPP = {
    "int": "int", "long": "long long", "double": "double", "bool": "bool", "string": "string", "char": "char",
    "ListNode": "ListNode*", "TreeNode": "TreeNode*",
}  # fmt: skip
_JAVA = {
    "int": "int", "long": "long", "double": "double", "bool": "boolean", "string": "String", "char": "char",
    "ListNode": "ListNode", "TreeNode": "TreeNode",
}  # fmt: skip
_PY = {
    "int": "int", "long": "int", "double": "float", "bool": "bool", "string": "str", "char": "str",
    "ListNode": "Optional[ListNode]", "TreeNode": "Optional[TreeNode]",
}  # fmt: skip

_NODE_COMMENTS = {
    "ListNode": {
        "cpp": "// struct ListNode { int val; ListNode* next; };\n",
        "java": "// class ListNode { int val; ListNode next; }\n",
        "python": "# class ListNode: val: int; next: Optional[ListNode]\n",
        "javascript": "// ListNode: { val: number, next: ListNode | null }\n",
    },
    "TreeNode": {
        "cpp": "// struct TreeNode { int val; TreeNode* left; TreeNode* right; };\n",
        "java": "// class TreeNode { int val; TreeNode left; TreeNode right; }\n",
        "python": "# class TreeNode: val: int; left: Optional[TreeNode]; right: Optional[TreeNode]\n",
        "javascript": "// TreeNode: { val: number, left: TreeNode | null, right: TreeNode | null }\n",
    },
}


def camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(w[:1].upper() + w[1:] for w in rest)


def _split(t: str) -> tuple[str, int]:
    return t.replace("[]", ""), t.count("[]")


def cpp_type(t: str, param: bool = False) -> str:
    base, depth = _split(t)
    out = _CPP[base]
    for _ in range(depth):
        out = f"vector<{out}>"
    if param and depth:
        out += "&"
    return out


def java_type(t: str) -> str:
    base, depth = _split(t)
    return _JAVA[base] + "[]" * depth


def py_type(t: str) -> str:
    base, depth = _split(t)
    out = _PY[base]
    for _ in range(depth):
        out = f"list[{out}]"
    return out


def starter_code(sig: Signature) -> dict[str, str]:
    types = {p.type for p in sig.params} | {sig.returns}
    header = {lang: "".join(_NODE_COMMENTS[n][lang] for n in ("ListNode", "TreeNode") if n in types) for lang in LANGUAGES}
    fn = camel(sig.name)
    cpp_params = ", ".join(f"{cpp_type(p.type, True)} {camel(p.name)}" for p in sig.params)
    java_params = ", ".join(f"{java_type(p.type)} {camel(p.name)}" for p in sig.params)
    py_params = ", ".join(f"{p.name}: {py_type(p.type)}" for p in sig.params)
    js_params = ", ".join(camel(p.name) for p in sig.params)
    return {
        "cpp": f"{header['cpp']}{cpp_type(sig.returns)} {fn}({cpp_params}) {{\n    \n}}\n",
        "java": f"{header['java']}{java_type(sig.returns)} {fn}({java_params}) {{\n    \n}}\n",
        "python": f"{header['python']}def {sig.name}({py_params}) -> {py_type(sig.returns)}:\n    pass\n",
        "javascript": f"{header['javascript']}function {fn}({js_params}) {{\n  \n}}\n",
    }


def show(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))


def show_args(sig: Signature, args: dict[str, Any]) -> str:
    return ", ".join(f"{p.name} = {show(args[p.name])}" for p in sig.params)
