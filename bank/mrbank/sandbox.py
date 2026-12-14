"""Run the verification harness on one candidate, inside a throwaway Docker container.

Container limits: no network, read-only root filesystem, 512 MB memory, 1 CPU, 64 processes,
all Linux capabilities dropped, no privilege escalation, runs as user `nobody`, wall-clock
timeout. One container per candidate, removed afterwards (--rm).

`run_local` runs the same harness in a plain subprocess. It is ONLY for unit tests and for
code we wrote ourselves; verify.py refuses to use it unless --unsafe-local is given.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .schema import VariantCandidate, Verification

HARNESS = Path(__file__).with_name("harness.py")
IMAGE = "python:3.12-slim"
RANDOM_CASES = 300


class SandboxError(RuntimeError):
    pass


def build_job(c: VariantCandidate, seed: int, random_cases: int = RANDOM_CASES) -> dict[str, Any]:
    return {
        "signature": c.signature.model_dump(),
        "compare": c.compare,
        "reference": c.reference_solution,
        "brute": c.brute_force,
        "gen": c.input_generator,
        "valid": c.input_validator,
        "examples": [{"args": e.args, "output": e.output} for e in c.examples],
        "tricky": [t.args for t in c.tricky_inputs],
        "random_cases": random_cases,
        "seed": seed,
        "max_runs": 2,
        "max_ms": 4000,
        "case_seconds": 5,
    }


def _parse(stdout: str, stderr: str, code: int) -> Verification:
    line = stdout.strip().splitlines()[-1] if stdout.strip() else ""
    try:
        return Verification.model_validate(json.loads(line))
    except (json.JSONDecodeError, ValueError):
        tail = (stderr or stdout).strip()[-500:]
        return Verification(ok=False, failures=[f"harness gave no result (exit {code}): {tail}"])


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def ensure_image(image: str = IMAGE) -> None:
    if subprocess.run(["docker", "image", "inspect", image], capture_output=True).returncode != 0:
        r = subprocess.run(["docker", "pull", image], capture_output=True, text=True)
        if r.returncode != 0:
            raise SandboxError(f"could not pull {image}: {r.stderr.strip()}")


def run_docker(job: dict[str, Any], timeout_s: int = 120, image: str = IMAGE) -> Verification:
    cmd = [
        "docker", "run", "--rm", "-i",
        "--network", "none",
        "--read-only", "--tmpfs", "/tmp:size=16m",
        "--memory", "512m", "--memory-swap", "512m",
        "--cpus", "1", "--pids-limit", "64",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--user", "65534:65534",
        "-v", f"{HARNESS}:/harness/harness.py:ro",
        image, "python", "-I", "-B", "/harness/harness.py",
    ]  # fmt: skip
    try:
        r = subprocess.run(cmd, input=json.dumps(job), capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return Verification(ok=False, failures=[f"sandbox timed out after {timeout_s}s"])
    return _parse(r.stdout, r.stderr, r.returncode)


def run_local(job: dict[str, Any], timeout_s: int = 120) -> Verification:
    try:
        r = subprocess.run(
            [sys.executable, "-I", "-B", str(HARNESS)],
            input=json.dumps(job),
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return Verification(ok=False, failures=[f"local run timed out after {timeout_s}s"])
    return _parse(r.stdout, r.stderr, r.returncode)
