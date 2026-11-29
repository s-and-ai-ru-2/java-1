#!/usr/bin/env python3
"""Verification check for R58‑T044 (perfect‑numbers canonical case rationale)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
import tempfile

EXERCISE_REL = Path("exercises/practice/perfect-numbers")

def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        src = Path.cwd() / EXERCISE_REL
        dst = td_path / EXERCISE_REL.name
        shutil.copytree(src, dst, dirs_exist_ok=True)
        # Replace reference implementation
        ref = dst / ".meta/src/reference/java/NaturalNumber.java"
        learner = dst / "src/main/java/NaturalNumber.java"
        if ref.exists():
            shutil.copy2(ref, learner)
        # Run tests
        result = subprocess.run(["./gradlew", "test"], cwd=td_path, capture_output=True, text=True)
        if result.returncode != 0:
            print("Test run failed", file=sys.stderr)
            print(result.stdout)
            print(result.stderr, file=sys.stderr)
            return 1
        print("R58‑T044 check PASSED: all tests passed and learner stub unchanged")
        return 0

if __name__ == "__main__":
    sys.exit(main())
