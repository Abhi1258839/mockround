"""Run submitted code for real (CLAUDE.md 8.5) by handing it to the Node program in api/runner.

The code runs inside WebAssembly with an in-memory file system, no network, a memory cap and a time
limit per case. The child process gets no environment variables, so no API key can leak, and it is
never sent the expected answers: results are compared here.
"""

from __future__ import annotations

import ast
import asyncio
import json
import logging
import math
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config import Settings

log = logging.getLogger("mockround.runner")
RUNNER_DIR = Path(__file__).resolve().parents[2] / "runner"
LANGUAGES = ("cpp", "python", "javascript")  # Java has no small WebAssembly toolchain yet
MIN_NODE = 22


@dataclass
class CaseResult:
    value: Any = None
    error: str | None = None  # crash message, or "took too long"


@dataclass
class RunResult:
    compile_error: str | None
    cases: list[CaseResult]


class CodeRunner:
    def __init__(
        self, node: str, languages: tuple[str, ...], case_ms: int, total_seconds: float, lock_down: bool
    ) -> None:
        self.node = node
        self.languages = languages
        self.case_ms = case_ms
        self.total_seconds = total_seconds
        self.lock_down = lock_down
        self._one_at_a_time = asyncio.Semaphore(1)  # compiling C++ needs ~500 MB

    def supports(self, language: str) -> bool:
        return language in self.languages

    async def run(
        self, language: str, code: str, signature: dict[str, Any], cases: list[dict[str, Any]]
    ) -> RunResult | None:
        """None means the runner couldn't do its job (not that the code is wrong)."""
        if not self.supports(language) or not cases:
            return None
        name = signature["name"]
        job = {
            "language": language,
            "code": code,
            "fn": name if language == "python" else camel(name),
            "params": signature["params"],
            "returns": signature["returns"],
            "cases": cases,
            "caseMs": self.case_ms,
        }
        async with self._one_at_a_time:
            # A thread, not asyncio's subprocess: that one doesn't work under uvicorn --reload on Windows.
            out = await asyncio.to_thread(self._call, job)
        if out is None or out.get("status") == "unsupported":
            return None
        if out["status"] == "compile_error":
            return RunResult(str(out.get("message") or "does not compile"), [])
        results = [
            CaseResult(error="took too long")
            if r.get("timeout")
            else CaseResult(error=str(r["error"]))
            if "error" in r
            else CaseResult(value=r.get("value"))
            for r in out["results"]
        ]
        return RunResult(None, results) if len(results) == len(cases) else None

    def _call(self, job: dict[str, Any]) -> dict[str, Any] | None:
        flags = (
            ["--no-warnings", "--single-threaded", "--liftoff-only"] if job["language"] == "cpp" else ["--no-warnings"]
        )
        if self.lock_down:  # a second fence around the WebAssembly one: Node itself may only read this folder
            flags += ["--permission", "--allow-worker", f"--allow-fs-read={RUNNER_DIR}"]
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "SystemRoot") if k in os.environ}
        try:
            r = subprocess.run(
                [self.node, *flags, str(RUNNER_DIR / "run.mjs")],
                input=json.dumps(job).encode(),
                capture_output=True,
                timeout=self.total_seconds,
                env=env,
                cwd=RUNNER_DIR,
            )
            out: dict[str, Any] = json.loads(r.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
            return out
        except subprocess.TimeoutExpired:
            log.warning("code runner gave no result in %.0fs language=%s", self.total_seconds, job["language"])
        except (OSError, ValueError, IndexError):
            detail = r.stderr.decode("utf-8", "replace")[-500:] if "r" in locals() else ""
            log.exception("code runner failed language=%s stderr=%s", job["language"], detail)
        return None


def make_runner(settings: Settings) -> CodeRunner | None:
    """The runner, or None (with the reason in the log) when it isn't installed or is switched off."""
    wanted = [x.strip() for x in settings.code_runner_languages.split(",") if x.strip()]
    languages = tuple(x for x in LANGUAGES if x in wanted)
    if not languages:
        return None
    node = shutil.which(settings.code_runner_node)
    if node is None or not (RUNNER_DIR / "node_modules").is_dir():
        log.warning("code runner off: install Node %d+ and run `npm ci` in api/runner. AI-only judging.", MIN_NODE)
        return None
    try:
        version = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
        major, minor = (int(x) for x in version.lstrip("v").split(".")[:2])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        log.exception("code runner off: can't read the Node version")
        return None
    if major < MIN_NODE:
        log.warning("code runner off: Node %s is too old, %d or newer is needed. AI-only judging.", version, MIN_NODE)
        return None
    log.info("code runner on: %s (Node %s)", ", ".join(languages), version)
    lock_down = (major, minor) >= (22, 13)
    return CodeRunner(node, languages, settings.code_case_ms, settings.code_run_seconds, lock_down)


# ---------------------------------------------------------------- signatures and values


def camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(w[:1].upper() + w[1:] for w in rest)


_CPP_BASE = {"int": "int", "long long": "long", "double": "double", "bool": "bool", "string": "string", "char": "char"}


def _from_cpp(t: str) -> str | None:
    t = t.replace("&", "").strip()
    if m := re.fullmatch(r"vector<(.+)>", t):
        inner = _from_cpp(m[1])
        return f"{inner}[]" if inner else None
    return _CPP_BASE.get(t) or {"ListNode*": "ListNode", "TreeNode*": "TreeNode"}.get(t)


def signature_of(problem: dict[str, Any]) -> dict[str, Any] | None:
    """The stored signature, or one read from the starter code (the five seed problems have none stored)."""
    if problem.get("signature"):
        stored: dict[str, Any] = problem["signature"]
        return stored
    starter = problem.get("starter_code") or {}
    cpp = re.search(r"^([\w<>* ]+?)\s+(\w+)\((.*)\)\s*\{", starter.get("cpp", ""), re.M)
    py = re.search(r"^def (\w+)\((.*)\)", starter.get("python", ""), re.M)
    if not cpp or not py:
        return None
    names = [p.split(":")[0].strip() for p in re.findall(r"\w+\s*:[^,]+(?:\[[^\]]*\])?", py[2])]
    params = [m for m in (re.fullmatch(r"\s*(.+?)[\s&]+(\w+)\s*", p) for p in cpp[3].split(",")) if m]
    types = [_from_cpp(m[1]) for m in params]
    returns = _from_cpp(cpp[1])
    if returns is None or None in types or [m[2] for m in params] != [camel(n) for n in names]:
        return None
    return {
        "name": py[1],
        "params": [{"name": n, "type": t} for n, t in zip(names, types, strict=True)],
        "returns": returns,
    }


class UnreadableError(ValueError):
    pass


def parse_value(text: str, type_: str) -> Any:
    """'[0, 3]', 'True', "'ab'" -> a plain value of the given type."""
    text = text.strip().rstrip(";,").strip()
    value: Any
    try:
        value = json.loads(text)
    except ValueError:
        try:
            value = ast.literal_eval(
                re.sub(r"\b(true|false|null)\b", lambda m: {"true": "True", "false": "False"}.get(m[0], "None"), text)
            )
        except (ValueError, SyntaxError, MemoryError, RecursionError) as e:
            if type_ == "string" and text and text[0] not in "[{\"'":
                return text
            raise UnreadableError(text[:100]) from e
    value = _plain(value)
    if not fits(value, type_):
        raise UnreadableError(f"{text[:100]} is not {type_}")
    return value


def _plain(v: Any) -> Any:
    return [_plain(x) for x in v] if isinstance(v, (list, tuple)) else v


def fits(v: Any, t: str) -> bool:
    if t == "TreeNode":
        return isinstance(v, list) and all(x is None or fits(x, "int") for x in v)
    if t == "ListNode":
        t = "int[]"
    if t.endswith("[]"):
        return isinstance(v, list) and all(fits(x, t[:-2]) for x in v)
    if t in ("int", "long"):
        return isinstance(v, int) and not isinstance(v, bool) and abs(v) < 2 ** (31 if t == "int" else 63)
    if t == "double":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "bool":
        return isinstance(v, bool)
    return isinstance(v, str) and (t == "string" or len(v) == 1)


def parse_args(text: str, signature: dict[str, Any]) -> dict[str, Any]:
    """'a = [1, 2], x = 3' -> {'a': [1, 2], 'x': 3}."""
    starts: list[tuple[int, int]] = []
    pos = 0
    for p in signature["params"]:
        m = re.compile(rf"(?:^|[,;\s])\s*{re.escape(p['name'])}\s*=\s*").search(text, pos)
        if m is None:
            raise UnreadableError(f"no value for {p['name']} in {text[:100]}")
        starts.append((m.start(), m.end()))
        pos = m.end()
    ends = [s for s, _ in starts[1:]] + [len(text)]
    return {
        p["name"]: parse_value(text[b:e], p["type"])
        for p, (_, b), e in zip(signature["params"], starts, ends, strict=True)
    }


def show(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 200 else text[:200] + "..."


def same(got: Any, want: Any, compare: str = "exact") -> bool:
    if isinstance(want, bool) or isinstance(got, bool):
        return isinstance(got, (bool, int)) and isinstance(want, (bool, int)) and got == want
    if isinstance(got, (int, float)) and isinstance(want, (int, float)):
        # 2.0 for 2 is fine (JavaScript has no integers); 2.5 for 2 isn't.
        exact = isinstance(want, int) and compare != "float"
        return got == want if exact else math.isclose(got, want, rel_tol=1e-6, abs_tol=1e-6)
    if isinstance(got, list) and isinstance(want, list):
        if compare == "unordered":
            got, want = (sorted(v, key=lambda x: json.dumps(x, sort_keys=True)) for v in (got, want))
        inner = "exact" if compare == "unordered" else compare
        return len(got) == len(want) and all(same(g, w, inner) for g, w in zip(got, want, strict=True))
    return bool(got == want)


def python_source(reference: str) -> str:
    """The runnable part of a stored reference solution (some have an explanation in front, or code fences)."""
    if m := re.search(r"```(?:python)?\s*\n(.*?)```", reference, re.S):
        return m[1]
    return reference.split("Python reference:", 1)[-1]
