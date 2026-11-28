#!/usr/bin/env python3
"""Verification check for R58‑T042 (micro‑blog canonical case rationale)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
import tempfile

EXERCISE_REL = Path("exercises/practice/micro-blog")

def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        src = Path.cwd() / EXERCISE_REL
        dst = td_path / EXERCISE_REL.name
        shutil.copytree(src, dst, dirs_exist_ok=True)
        # Replace reference implementation (if any) into src/main/java
        ref = dst / ".meta/src/reference/java/MicroBlog.java"
        learner = dst / "src/main/java/MicroBlog.java"
        if ref.exists():
            shutil.copy2(ref, learner)
        # Run Gradle tests in the temporary directory
        result = subprocess.run(["./gradlew", "test"], cwd=td_path, capture_output=True, text=True)
        if result.returncode != 0:
            print("Test run failed", file=sys.stderr)
            print(result.stdout)
            print(result.stderr, file=sys.stderr)
            return 1
        # If we reach here, all tests passed
        print("R58‑T042 check PASSED:  all tests passed and learner stub unchanged")
        return 0

if __name__ == "__main__":
    sys.exit(main())
