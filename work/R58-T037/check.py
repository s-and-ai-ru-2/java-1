#!/usr/bin/env python3
"""Isolated verification for R58-T037 (binary-search)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "binary-search"
WORK_DIR = Path(__file__).resolve().parent
MICRO_EXAMPLE = WORK_DIR / "MicroExample.java"
HINTS_FILE = EXERCISE_DIR / ".docs" / "hints.md"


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


def run_reference_tests(env: dict) -> dict:
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_rel = config["files"]["test"][0]
    ref_path = EXERCISE_DIR / config["files"]["example"][0]

    with tempfile.TemporaryDirectory(prefix="r58-t037-test-") as tmp:
        scratch = Path(tmp) / "binary-search"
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
        cases = []
        for xf in xml_files:
            root = ET.parse(xf).getroot()
            total += int(root.attrib.get("tests", 0))
            failures += int(root.attrib.get("failures", 0))
            errors += int(root.attrib.get("errors", 0))
            skipped += int(root.attrib.get("skipped", 0))
            for tc in root.findall("testcase"):
                status = "passed"
                if tc.find("failure") is not None:
                    status = "failed"
                elif tc.find("error") is not None:
                    status = "error"
                elif tc.find("skipped") is not None:
                    status = "skipped"
                cases.append({"name": tc.attrib.get("name"), "status": status})

        return {
            "returncode": proc.returncode,
            "total": total,
            "failures": failures,
            "errors": errors,
            "skipped": skipped,
            "executed": total - skipped,
            "cases": cases,
        }


def run_micro_example(env: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix="r58-t037-micro-") as tmp:
        tmp_dir = Path(tmp)
        target = tmp_dir / "MicroExample.java"
        shutil.copy2(MICRO_EXAMPLE, target)

        compile_proc = subprocess.run(
            ["javac", str(target)],
            cwd=tmp_dir,
            env=env,
            capture_output=True,
            text=True,
        )
        if compile_proc.returncode != 0:
            raise RuntimeError(f"javac failed: {compile_proc.stderr}")

        run_proc = subprocess.run(
            ["java", "-cp", str(tmp_dir), "MicroExample"],
            cwd=tmp_dir,
            env=env,
            capture_output=True,
            text=True,
        )
        if run_proc.returncode != 0:
            raise RuntimeError(f"java failed: {run_proc.stderr}")

        lines = [line.strip() for line in run_proc.stdout.strip().splitlines()]
        return {"returncode": run_proc.returncode, "output_lines": lines}


def main() -> int:
    env = detect_java_env()
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_path = EXERCISE_DIR / config["files"]["solution"][0]

    stub_before = sha256_file(solution_path)
    if "UnsupportedOperationException" not in solution_path.read_text(encoding="utf-8"):
        print("FAIL: learner stub appears modified/solved", file=sys.stderr)
        return 1

    test_res = run_reference_tests(env)
    if test_res["returncode"] != 0 or test_res["executed"] <= 0 or test_res["failures"] > 0 or test_res["errors"] > 0 or test_res["skipped"] > 0:
        print(f"FAIL: reference tests failed: {test_res}", file=sys.stderr)
        return 1

    expected_micro = [
        "small == : true",
        "small compareTo: true",
        "large == : false",
        "large compareTo: true",
    ]
    micro_res = run_micro_example(env)
    if micro_res["output_lines"] != expected_micro:
        print(f"FAIL: micro-example output mismatch: {micro_res['output_lines']}", file=sys.stderr)
        return 1

    hints_text = HINTS_FILE.read_text(encoding="utf-8")
    for line in expected_micro:
        if line not in hints_text:
            print(f"FAIL: expected output '{line}' missing from hints.md", file=sys.stderr)
            return 1

    stub_after = sha256_file(solution_path)
    if stub_before != stub_after:
        print("FAIL: learner stub hash changed", file=sys.stderr)
        return 1

    java_ver = subprocess.run(["java", "-version"], env=env, capture_output=True, text=True)
    summary = {
        "task": "R58-T037",
        "exercise": "binary-search",
        "learner_stub_sha256": stub_after,
        "reference_tests": test_res,
        "micro_example": {"expected": expected_micro, "actual": micro_res["output_lines"]},
        "tool_versions": {
            "python": sys.version.split()[0],
            "java": java_ver.stderr.strip().splitlines()[0] if java_ver.stderr else java_ver.stdout.strip(),
        },
    }
    (WORK_DIR / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"PASS: {test_res['executed']} reference tests passed; micro-example outputs verified and match hints.md; "
        f"learner stub untouched ({stub_after[:12]})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
