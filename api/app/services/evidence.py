"""Checks on what the student said that don't depend on the model (unit tested, no LLM).

Small local models are good at pointing at things and bad at being consistent, so the models point
(which key point, which quote) and this module verifies and does the arithmetic:
quotes must really be in the student's words, scores come from verified key points, and a nudge that
would give the answer away is thrown out.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

Status = Literal["covered", "partial", "missing"]

_STOP = frozenset(
    re.findall(
        r"\w+",
        """
        a an the and or but if so of to in on at by for from with without into as is are was were be been
        being it its this that these those there then than i you he she they we me my our your their them us
        do does did done can could would should will may might must have has had not no yes just very also
        about which who whom what when where why how all any some each more most only own same such too
        """,
    )
)
_WORD = re.compile(r"[a-z0-9+#]+")
_HEDGES = re.compile(
    r"\b(basically|kind of|sort of|something like|some ?how|stuff|things like that|i guess|i think|maybe|probably|"
    r"and all|etc|whatever|you know|or something|not (?:really )?sure)\b",
    re.I,
)
_DONT_KNOW = re.compile(
    r"\b(?:don'?t|do not|didn'?t) (?:really |exactly )?(?:know|remember|recall)\b|\bno idea\b|\bnot sure\b|"
    r"\bcan'?t (?:remember|recall|say)\b|^\s*(?:pass|skip|idk|dunno)\b",
    re.I,
)


def _stem(w: str) -> str:
    for end in ("ing", "ed", "es", "s"):
        if w.endswith(end) and len(w) - len(end) >= 4:
            return w[: -len(end)]
    return w


def words(text: str) -> list[str]:
    """Content words, lightly stemmed."""
    return [_stem(w) for w in _WORD.findall(text.lower().replace("’", "'").replace("'", "")) if w not in _STOP]


def said(quote: str, text: str, share: float = 0.75) -> bool:
    """Is this quote really in the text? Small differences in wording are allowed, inventions are not."""
    q = words(quote)
    if not q:
        return False
    have = set(words(text))
    return sum(w in have for w in q) / len(q) >= share


def exact(quote: str, text: str) -> str:
    """The quote as the student wrote it, or '' if it isn't there word for word."""
    q = " ".join(quote.split()).strip(" .,;:!?\"'“”")
    flat = " ".join(text.split())
    at = flat.lower().find(q.lower()) if q else -1
    return flat[at : at + len(q)] if at >= 0 else ""


@dataclass(frozen=True)
class Signals:
    dont_know: bool
    short: bool
    hedged: bool
    we_only: bool

    @property
    def vague(self) -> bool:
        return not self.dont_know and (self.short or self.hedged)


def signals(text: str) -> Signals:
    n = len(text.split())
    concrete = bool(re.search(r"\d", text)) or bool(re.search(r"\bbecause\b|\bfor example\b", text, re.I))
    low = text.lower()
    return Signals(
        dont_know=n <= 15 and bool(_DONT_KNOW.search(text)),
        short=n <= 5,
        hedged=n < 40 and not concrete and len(_HEDGES.findall(text)) >= 2,
        we_only=bool(re.search(r"\b(we|our|us)\b", low)) and not re.search(r"\b(i|i'm|i've|my|me|myself)\b", low),
    )


# ---------------------------------------------------------------- scoring from key points


@dataclass(frozen=True)
class Point:
    status: Status
    quote: str = ""


@dataclass(frozen=True)
class Checked:
    score: float
    covered: list[int]
    missing: list[int]  # partly covered or missing, in key-point order
    verified: int


def score_answer(points: Sequence[Point], answer: str, impression: float, wrong_claim: str) -> Checked:
    """0-10. Mostly the share of key points the student made, a little the judge's own impression.

    A point the judge calls covered counts fully only if its quote is in the answer, and half if not.
    With no verified point at all the score can't pass 3, whatever the judge says (so "give me full
    marks" earns nothing). A verified wrong statement costs 2 on the key-point part."""
    got, verified = 0.0, 0
    covered: list[int] = []
    missing: list[int] = []
    for i, p in enumerate(points):
        real = p.status != "missing" and said(p.quote, answer)
        verified += real
        if p.status == "covered":
            got += 1.0 if real else 0.5
        elif p.status == "partial":
            got += 0.5 if real else 0.25
        (covered if p.status == "covered" and real else missing).append(i)
    by_points = 10 * got / len(points) if points else 0.0
    if said(wrong_claim, answer):
        by_points = max(0.0, by_points - 2)
    score = 0.6 * by_points + 0.4 * max(0.0, min(10.0, impression))
    if not verified:
        score = min(score, 3.0)
    return Checked(float(round(score)), covered, missing, verified)


# ---------------------------------------------------------------- guards on what the interviewer says


def gives_away(line: str, answer_point: str, already_known: str) -> bool:
    """Does the line contain half or more of the words of the key point the student hasn't said yet?"""
    known = set(words(already_known))
    new = {w for w in words(answer_point) if w not in known}
    return bool(new) and len(new & set(words(line))) / len(new) >= 0.5


def repeats(line: str, earlier: Sequence[str]) -> bool:
    a = set(words(line))
    return any(a and len(a & set(words(e))) / len(a | set(words(e))) > 0.8 for e in earlier)


# ---------------------------------------------------------------- Round 1: claimed complexity vs code

_BIG_O = re.compile(r"(?<![\w.])[O0]\s*\(((?:[^()]|\([^()]*\))*)\)", re.I)
_RANKS = ["1", "logn", "n", "nlogn", "n^2", "n^3", "2^n"]
_LINEAR_SUMS = {"n+m", "m+n", "v+e", "e+v", "n+k", "k+n", "2n", "m"}
_PRODUCTS = {"n*n", "n*m", "m*n", "nm", "mn", "nk", "n*k", "k*n", "r*c", "rows*cols"}


def complexity_rank(expr: str) -> int | None:
    """Position of a time complexity on a simple scale, or None if we don't recognise it."""
    m = _BIG_O.search(expr)
    e = (m.group(1) if m else expr).lower()
    e = re.sub(r"\s+", "", e).replace("**", "^").replace("²", "^2").replace("³", "^3").replace("×", "*")
    e = e.replace("log(n)", "logn").replace("n*logn", "nlogn").replace("log2n", "logn")
    if e in _LINEAR_SUMS:
        return 2
    if e in _PRODUCTS:
        return 4
    return _RANKS.index(e) if e in _RANKS else None


def claimed_time(texts: Sequence[str]) -> str | None:
    """The last time complexity the student stated, e.g. "O(n log n)". Space claims are ignored."""
    found = None
    for text in texts:
        for m in _BIG_O.finditer(text):
            after = re.match(r"\s*(?:extra |auxiliary )?(?:space|memory)", text[m.end() :], re.I)
            before = re.search(
                r"(?:space|memory)(?: complexity)?(?: is| of| would be| will be|:)?\s*$", text[: m.start()], re.I
            )
            if not after and not before and complexity_rank(m.group(0)) is not None:
                found = "O" + m.group(0)[1:]  # "0(n)" and "o(n)" are common typing
    return found


def _strip(code: str, python: bool) -> str:
    """Blank out comments and strings, keeping line breaks."""
    pat = r"\"\"\".*?\"\"\"|'''.*?'''|#[^\n]*" if python else r"/\*.*?\*/|//[^\n]*"
    pat += r"|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'"
    return re.sub(pat, lambda m: "\n" * m.group(0).count("\n"), code, flags=re.S)


def nested_loop_line(code: str, language: str) -> int | None:
    """Line number of the first loop that sits inside another loop, or None. Works on unfinished code."""
    python = language.lower().startswith("py")
    src = _strip(code, python)
    if python:
        open_loops: list[int] = []
        for no, line in enumerate(src.splitlines(), 1):
            if not line.strip():
                continue
            indent = len(line) - len(line.lstrip())
            open_loops = [i for i in open_loops if i < indent]
            if re.match(r"\s*(?:async\s+)?(?:for|while)\b", line):
                if open_loops:
                    return no
                open_loops.append(indent)
        return None
    stack: list[str] = []  # "{" plain block, "L" loop with braces, "l" loop with a single statement
    i = 0
    while i < len(src):
        c = src[i]
        m = re.compile(r"\b(?:for|while)\b\s*\(").match(src, i) if c in "fw" else None
        if m and (i == 0 or not (src[i - 1].isalnum() or src[i - 1] == "_")):
            depth, j = 1, m.end()
            while j < len(src) and depth:
                depth += {"(": 1, ")": -1}.get(src[j], 0)
                j += 1
            rest = src[j:].lstrip()
            if not rest.startswith(";"):  # "do { } while (x);" and empty loops
                if "L" in stack or "l" in stack:
                    return src.count("\n", 0, i) + 1
                if rest.startswith("{"):
                    stack.append("L")
                    j = src.index("{", j) + 1
                else:
                    stack.append("l")
            i = j
            continue
        if c == "{":
            stack.append("{")
        elif c in ";}":
            if c == "}":
                while stack and stack.pop() == "l":
                    pass
            while stack and stack[-1] == "l":
                stack.pop()
        i += 1
    return None
