#!/usr/bin/env python3
"""Isolated verification for R58-T038 (sum-of-multiples)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "sum-of-multiples"
CHECKER_SCRIPT = REPO_ROOT / "tools" / "course_checks" / "r58-t038.py"
WORK_DIR = Path(__file__).resolve().parent


def detect_java_env():
    env = os.environ.copy()
    if "JAVA_HOME" not in env:
        hb_jdk = Path("/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home")
        if hb_jdk.exists():
            env["JAVA_HOME"] = str(hb_jdk)
            env["PATH"] = f"{hb_jdk / 'bin'}:{env.get('PATH', '')}"
    return env


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_checker(exercise_dir: Path, config_path: Path | None = None) -> dict:
    cmd = [sys.executable, str(CHECKER_SCRIPT), "--exercise-dir", str(exercise_dir)]
    if config_path is not None:
        cmd.extend(["--config", str(config_path)])
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return {
        "returncode": proc.returncode,
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
    }


def run_reference_tests(env: dict) -> dict:
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_rel = config["files"]["test"][0]
    ref_path = EXERCISE_DIR / config["files"]["example"][0]

    with tempfile.TemporaryDirectory(prefix="r58-t038-test-") as tmp:
        scratch = Path(tmp) / "sum-of-multiples"
        shutil.copytree(EXERCISE_DIR, scratch, symlinks=True)
        shutil.copy2(ref_path, scratch / solution_rel)

        test_file = scratch / test_rel
        content = re.sub(r'@Disabled\([^)]*\)\s*\n', '', test_file.read_text(encoding="utf-8"))
        test_file.write_text(content, encoding="utf-8")

        proc = subprocess.run(
            ["./gradlew", "test", "--no-daemon"],
            cwd=scratch,
            env=env,
            capture_output=True,
            text=True,
        )

        results_dir = scratch / "build" / "test-results" / "test"
        xml_files = sorted(results_dir.glob("TEST-*.xml")) if results_dir.exists() else []
        total = failures = errors = skipped = 0
        for xf in xml_files:
            root = ET.parse(xf).getroot()
            total += int(root.attrib.get("tests", 0))
            failures += int(root.attrib.get("failures", 0))
            errors += int(root.attrib.get("errors", 0))
            skipped += int(root.attrib.get("skipped", 0))

        return {
            "returncode": proc.returncode,
            "total": total,
            "failures": failures,
            "errors": errors,
            "skipped": skipped,
            "executed": total - skipped,
        }


def main() -> int:
    env = detect_java_env()
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_path = EXERCISE_DIR / config["files"]["solution"][0]

    stub_before = sha256_file(solution_path)
    if "UnsupportedOperationException" not in solution_path.read_text(encoding="utf-8"):
        print("FAIL: learner stub appears modified/solved", file=sys.stderr)
        return 1

    # 1. Real config must pass
    real_res = run_checker(EXERCISE_DIR)
    if real_res["returncode"] != 0:
        print(f"FAIL: real config check failed: {real_res}", file=sys.stderr)
        return 1

    # 2. Three deliberately invalid metadata fixtures must fail for intended reasons
    fixture_results = {}
    with tempfile.TemporaryDirectory(prefix="r58-t038-fixtures-") as tmp:
        tmp_dir = Path(tmp)
        cases = [
            ("missing_reference", "example", [".meta/src/reference/java/DoesNotExist.java"], "missing-example"),
            ("missing_test", "test", ["src/test/java/MissingTest.java"], "missing-test"),
            ("outside_exercise", "solution", ["../outside/SumOfMultiples.java"], "outside-exercise"),
        ]
        for name, key, replacement, expected_err in cases:
            bad_cfg = json.loads(json.dumps(config))
            bad_cfg["files"][key] = replacement
            cfg_file = tmp_dir / f"{name}.json"
            cfg_file.write_text(json.dumps(bad_cfg), encoding="utf-8")
            res = run_checker(EXERCISE_DIR, cfg_file)
            fixture_results[name] = res
            if res["returncode"] == 0 or expected_err not in res["stderr"]:
                print(
                    f"FAIL: fixture '{name}' did not fail with '{expected_err}': {res}",
                    file=sys.stderr,
                )
                return 1

    # 3. Reference tests in isolated copy
    test_res = run_reference_tests(env)
    if test_res["returncode"] != 0 or test_res["executed"] <= 0 or test_res["failures"] > 0 or test_res["errors"] > 0 or test_res["skipped"] > 0:
        print(f"FAIL: reference tests failed: {test_res}", file=sys.stderr)
        return 1

    stub_after = sha256_file(solution_path)
    if stub_before != stub_after:
        print("FAIL: learner stub hash changed", file=sys.stderr)
        return 1

    java_ver = subprocess.run(["java", "-version"], env=env, capture_output=True, text=True)
    summary = {
        "task": "R58-T038",
        "exercise": "sum-of-multiples",
        "learner_stub_sha256": stub_after,
        "real_config_check": real_res,
        "invalid_fixtures": fixture_results,
        "reference_tests": test_res,
        "tool_versions": {
            "python": sys.version.split()[0],
            "java": java_ver.stderr.strip().splitlines()[0] if java_ver.stderr else java_ver.stdout.strip(),
        },
    }
    (WORK_DIR / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"PASS: real config passed, all 3 invalid fixtures failed as expected, "
        f"{test_res['executed']} reference tests passed; learner stub untouched ({stub_after[:12]})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
