"""Shapes of everything the bank pipeline reads and writes, validated with Pydantic.

base_problems.yaml  -> BaseProblem
candidates/*.yaml|json -> VariantCandidate   (what the generator writes; nothing is trusted yet)
out/verified/*.json -> VerifiedVariant       (candidate + sandbox results; only these reach the DB)
"""

from __future__ import annotations

import keyword
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

TwistType = Literal["constraint", "output", "condition", "structure", "input", "combine"]
Difficulty = Literal["easy", "medium", "hard"]
Compare = Literal["exact", "unordered", "float"]

# Types a signature may use. The harness converts ListNode/TreeNode to and from plain lists,
# so every input and output in the bank is plain JSON.
TYPES = (
    "int", "long", "double", "bool", "string", "char",
    "int[]", "long[]", "double[]", "bool[]", "string[]", "char[]",
    "int[][]", "char[][]", "string[][]",
    "ListNode", "TreeNode",
)  # fmt: skip
TypeName = Literal[
    "int", "long", "double", "bool", "string", "char",
    "int[]", "long[]", "double[]", "bool[]", "string[]", "char[]",
    "int[][]", "char[][]", "string[][]",
    "ListNode", "TreeNode",
]  # fmt: skip

PATTERNS = (
    "arrays_hashing", "two_pointers", "sliding_window", "stack", "binary_search", "linked_list",
    "trees", "heaps", "graphs", "backtracking", "dp", "greedy", "intervals",
)  # fmt: skip

SNAKE = re.compile(r"^[a-z][a-z0-9_]*$")
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Param(Strict):
    name: str
    type: TypeName

    @field_validator("name")
    @classmethod
    def _snake(cls, v: str) -> str:
        if not SNAKE.match(v) or keyword.iskeyword(v):
            raise ValueError(f"parameter name must be snake_case and not a keyword: {v!r}")
        return v


class Signature(Strict):
    name: str = Field(description="Function name in snake_case, e.g. find_pair")
    params: list[Param] = Field(min_length=1)
    returns: TypeName

    @field_validator("name")
    @classmethod
    def _snake(cls, v: str) -> str:
        if not SNAKE.match(v):
            raise ValueError(f"function name must be snake_case: {v!r}")
        return v


class BaseProblem(Strict):
    slug: str
    title: str
    pattern: str
    difficulty: Difficulty
    statement: str = Field(description="Our own words. Never copied from another site.")
    core_idea: str = Field(description="The technique every variant must keep, one or two sentences.")
    signature: Signature
    suggested_twists: list[TwistType] = Field(min_length=3, max_length=4)

    @field_validator("slug")
    @classmethod
    def _slug(cls, v: str) -> str:
        if not SLUG.match(v):
            raise ValueError(f"slug must be kebab-case: {v!r}")
        return v

    @field_validator("pattern")
    @classmethod
    def _pattern(cls, v: str) -> str:
        if v not in PATTERNS:
            raise ValueError(f"unknown pattern {v!r}; use one of {PATTERNS}")
        return v


class Example(Strict):
    args: dict[str, Any]
    output: Any = Field(description="The output the author claims. The sandbox checks it against the reference.")
    explanation: str | None = None


class TrickyInput(Strict):
    args: dict[str, Any]
    why_tricky: str


class Followup(Strict):
    question: str
    key_points: list[str] = Field(min_length=2)


class VariantCandidate(Strict):
    """One generated variant. Every field is untrusted until verify.py has run it in the sandbox."""

    key: str = Field(description="<base-slug>--<short-twist-slug>, unique across the bank")
    base_slug: str
    twist_type: TwistType
    twist_summary: str = Field(description="One line: what changed compared with the base problem")
    title: str
    difficulty: Difficulty
    statement: str
    constraints: list[str] = Field(min_length=1)
    signature: Signature
    compare: Compare = "exact"
    examples: list[Example] = Field(min_length=2, max_length=3)
    approach: str = Field(description="Language-agnostic outline of the optimal approach (pseudocode level)")
    reference_solution: str = Field(description="Python source defining the function named in the signature")
    brute_force: str = Field(description="Obviously-correct slow Python solution, same function name")
    input_generator: str = Field(description="Python source defining gen(rng, size) -> dict of args")
    input_validator: str = Field(description="Python source defining valid(**args) -> bool, checking the constraints")
    tricky_inputs: list[TrickyInput] = Field(min_length=5, max_length=8)
    optimal_time: str
    optimal_space: str
    hints: list[str] = Field(min_length=3, max_length=3)
    followups: list[Followup] = Field(min_length=4, max_length=4)
    source: Literal["llm", "session", "seed"] = Field(
        default="llm",
        description="llm = generate_variants.py; session = written by Claude in a working session; seed = Phase 2 seed",
    )

    @field_validator("key")
    @classmethod
    def _key(cls, v: str) -> str:
        parts = v.split("--")
        if len(parts) != 2 or not all(SLUG.match(p) for p in parts):
            raise ValueError(f"key must look like base-slug--twist-slug: {v!r}")
        return v

    @model_validator(mode="after")
    def _consistent(self) -> VariantCandidate:
        if not self.key.startswith(self.base_slug + "--"):
            raise ValueError("key must start with the base slug")
        names = [p.name for p in self.signature.params]
        for i, ex in enumerate(self.examples):
            if sorted(ex.args) != sorted(names):
                raise ValueError(f"example {i + 1} args {sorted(ex.args)} != signature params {sorted(names)}")
        for i, t in enumerate(self.tricky_inputs):
            if sorted(t.args) != sorted(names):
                raise ValueError(f"tricky input {i + 1} args {sorted(t.args)} != signature params {sorted(names)}")
        fn = f"def {self.signature.name}("
        for label, src in (("reference_solution", self.reference_solution), ("brute_force", self.brute_force)):
            if fn not in src:
                raise ValueError(f"{label} must define {fn}...)")
        if "def gen(" not in self.input_generator:
            raise ValueError("input_generator must define gen(rng, size)")
        if "def valid(" not in self.input_validator:
            raise ValueError("input_validator must define valid(...)")
        return self


class Trace(Strict):
    args: dict[str, Any]
    expected: Any


class Verification(Strict):
    ok: bool
    random_cases: int = 0
    examples_checked: int = 0
    tricky_checked: int = 0
    max_size_ms: float | None = None
    failures: list[str] = Field(default_factory=list)
    tricky_expected: list[Any] = Field(default_factory=list)
    example_outputs: list[Any] = Field(default_factory=list)
    harness_version: str = ""


class VerifiedVariant(Strict):
    candidate: VariantCandidate
    verification: Verification
    verified_at: str
