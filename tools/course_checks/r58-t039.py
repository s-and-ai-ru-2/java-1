#!/usr/bin/env python3
"""Isolated test runner for exercises/practice/minesweeper."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

DEFAULT_EXERCISE_DIR = (
    Path(__file__).resolve().parents[2] / "exercises" / "practice" / "minesweeper"
)


def detect_java_env() -> dict[str, str]:
    env = os.environ.copy()
    if "JAVA_HOME" not in env:
        hb_jdk = Path("/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home")
        if hb_jdk.exists():
            env["JAVA_HOME"] = str(hb_jdk)
            env["PATH"] = f"{hb_jdk / 'bin'}:{env.get('PATH', '')}"
    return env


def run_isolated(
    exercise_dir: Path,
    solution_override: Path | None = None,
    test_filter: str | None = None,
    keep_disabled: bool = False,
) -> tuple[int, dict]:
    exercise_root = exercise_dir.resolve()
    config = json.loads((exercise_root / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_rel = config["files"]["test"][0]
    example_rel = config["files"]["example"][0]

    source_file = (solution_override or (exercise_root / example_rel)).resolve()
    env = detect_java_env()

    with tempfile.TemporaryDirectory(prefix="r58-t039-runner-") as tmp:
        scratch = Path(tmp) / exercise_root.name
        shutil.copytree(exercise_root, scratch, symlinks=True)
        shutil.copy2(source_file, scratch / solution_rel)

        test_file = scratch / test_rel
        if not keep_disabled:
            content = re.sub(r'@Disabled\([^)]*\)\s*\n', '', test_file.read_text(encoding="utf-8"))
            test_file.write_text(content, encoding="utf-8")

        cmd = ["./gradlew", "test", "--no-daemon"]
        if test_filter:
            cmd.extend(["--tests", test_filter])

        proc = subprocess.run(cmd, cwd=scratch, env=env, capture_output=True, text=True)

        results_dir = scratch / "build" / "test-results" / "test"
        xml_files = sorted(results_dir.glob("TEST-*.xml")) if results_dir.exists() else []
        total = failures = errors = skipped = 0
        for xf in xml_files:
            root = ET.parse(xf).getroot()
            total += int(root.attrib.get("tests", 0))
            failures += int(root.attrib.get("failures", 0))
            errors += int(root.attrib.get("errors", 0))
            skipped += int(root.attrib.get("skipped", 0))

        executed = total - skipped
        summary = {
            "returncode": proc.returncode,
            "total": total,
            "failures": failures,
            "errors": errors,
            "skipped": skipped,
            "executed": executed,
        }

        if proc.returncode != 0:
            return proc.returncode, summary
        if executed <= 0:
            return 2, summary
        if failures > 0 or errors > 0:
            return 1, summary
        return 0, summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Isolated runner for minesweeper.")
    parser.add_argument("--exercise-dir", type=Path, default=DEFAULT_EXERCISE_DIR)
    parser.add_argument("--solution", type=Path, default=None)
    parser.add_argument("--test-filter", type=str, default=None)
    parser.add_argument("--keep-disabled", action="store_true")
    args = parser.parse_args()

    code, summary = run_isolated(
        args.exercise_dir,
        solution_override=args.solution,
        test_filter=args.test_filter,
        keep_disabled=args.keep_disabled,
    )
    print(json.dumps(summary))
    if code != 0:
        print(f"FAIL: minesweeper isolated run failed (exit={code})", file=sys.stderr)
    else:
        print(f"PASS: {summary['executed']} minesweeper test(s) executed and passed.")
    return code


if __name__ == "__main__":
    sys.exit(main())
