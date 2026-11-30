#!/usr/bin/env python3
"""Isolated verification for R58-T039 (minesweeper)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "minesweeper"
RUNNER_SCRIPT = REPO_ROOT / "tools" / "course_checks" / "r58-t039.py"
WORK_DIR = Path(__file__).resolve().parent


def detect_java_env() -> dict[str, str]:
    env = os.environ.copy()
    if "JAVA_HOME" not in env:
        hb_jdk = Path("/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home")
        if hb_jdk.exists():
            env["JAVA_HOME"] = str(hb_jdk)
            env["PATH"] = f"{hb_jdk / 'bin'}:{env.get('PATH', '')}"
    return env


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_runner(extra_args: list[str], env: dict[str, str]) -> dict:
    proc = subprocess.run(
        [sys.executable, str(RUNNER_SCRIPT), *extra_args],
        env=env,
        capture_output=True,
        text=True,
    )
    return {
        "returncode": proc.returncode,
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
    }


def main() -> int:
    env = detect_java_env()
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_path = EXERCISE_DIR / config["files"]["solution"][0]

    initial_hash = sha256_file(solution_path)
    if "UnsupportedOperationException" not in solution_path.read_text(encoding="utf-8"):
        print("FAIL: learner stub appears modified/solved", file=sys.stderr)
        return 1

    # 1. Real reference must pass with >0 executed tests
    real_res = run_runner([], env)
    hash_after_real = sha256_file(solution_path)
    if real_res["returncode"] != 0 or hash_after_real != initial_hash:
        print(f"FAIL: real reference run failed or modified stub: {real_res}", file=sys.stderr)
        return 1
    real_metrics = json.loads(real_res["stdout"].splitlines()[0])
    if real_metrics["executed"] <= 0 or real_metrics["failures"] > 0 or real_metrics["errors"] > 0:
        print(f"FAIL: unexpected metrics for real reference: {real_metrics}", file=sys.stderr)
        return 1

    # 2. Deliberately failing reference must exit non-zero
    with tempfile.TemporaryDirectory(prefix="r58-t039-badref-") as tmp:
        bad_ref = Path(tmp) / "MinesweeperBoard.java"
        bad_ref.write_text(
            "import java.util.Collections;\n"
            "import java.util.List;\n"
            "class MinesweeperBoard {\n"
            "    MinesweeperBoard(List<String> board) {}\n"
            "    List<String> withNumbers() { return Collections.emptyList(); }\n"
            "}\n",
            encoding="utf-8",
        )
        fail_res = run_runner(["--solution", str(bad_ref)], env)
    hash_after_fail = sha256_file(solution_path)
    if fail_res["returncode"] == 0 or hash_after_fail != initial_hash:
        print(f"FAIL: failing reference exited 0 or modified stub: {fail_res}", file=sys.stderr)
        return 1

    # 3. Empty test selection must exit non-zero
    empty_res = run_runner(["--test-filter", "NonExistentTestMethod"], env)
    hash_after_empty = sha256_file(solution_path)
    if empty_res["returncode"] == 0 or hash_after_empty != initial_hash:
        print(f"FAIL: empty test selection exited 0 or modified stub: {empty_res}", file=sys.stderr)
        return 1

    java_ver = subprocess.run(["java", "-version"], env=env, capture_output=True, text=True)
    summary = {
        "task": "R58-T039",
        "exercise": "minesweeper",
        "learner_stub_sha256_initial": initial_hash,
        "learner_stub_sha256_after_real": hash_after_real,
        "learner_stub_sha256_after_fail": hash_after_fail,
        "learner_stub_sha256_after_empty": hash_after_empty,
        "real_reference": real_metrics,
        "failing_reference_returncode": fail_res["returncode"],
        "empty_selection_returncode": empty_res["returncode"],
        "tool_versions": {
            "python": sys.version.split()[0],
            "java": java_ver.stderr.strip().splitlines()[0] if java_ver.stderr else java_ver.stdout.strip(),
        },
    }
    (WORK_DIR / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"PASS: real reference ({real_metrics['executed']} tests) passed, failing reference exited {fail_res['returncode']}, "
        f"empty selection exited {empty_res['returncode']}; learner stub hash identical ({initial_hash[:12]})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
