#!/usr/bin/env python3
"""Isolated verification for R58-T036 (crypto-square)."""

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
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "crypto-square"
WORK_DIR = Path(__file__).resolve().parent
ALT_SOURCE = WORK_DIR / "alt" / "CryptoSquare.java"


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


def run_in_scratch(source_file: Path, enable_all_tests: bool, env: dict) -> dict:
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_rel = config["files"]["test"][0]

    with tempfile.TemporaryDirectory(prefix="r58-t036-") as tmp:
        scratch = Path(tmp) / "crypto-square"
        shutil.copytree(EXERCISE_DIR, scratch, symlinks=True)

        target_solution = scratch / solution_rel
        shutil.copy2(source_file, target_solution)

        test_file = scratch / test_rel
        if enable_all_tests:
            content = test_file.read_text(encoding="utf-8")
            content = re.sub(r'@Disabled\([^)]*\)\s*\n', '', content)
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
            "stdout_tail": proc.stdout.splitlines()[-15:],
            "stderr_tail": proc.stderr.splitlines()[-15:],
        }


def main() -> int:
    env = detect_java_env()
    config = json.loads((EXERCISE_DIR / ".meta" / "config.json").read_text(encoding="utf-8"))
    solution_path = EXERCISE_DIR / config["files"]["solution"][0]
    ref_path = EXERCISE_DIR / config["files"]["example"][0]

    stub_before = sha256_file(solution_path)
    stub_text = solution_path.read_text(encoding="utf-8")
    if "UnsupportedOperationException" not in stub_text:
        print("FAIL: learner stub appears to be modified/solved", file=sys.stderr)
        return 1

    ref_res = run_in_scratch(ref_path, enable_all_tests=True, env=env)
    alt_res = run_in_scratch(ALT_SOURCE, enable_all_tests=True, env=env)

    for label, res in [("reference", ref_res), ("alternative", alt_res)]:
        if res["returncode"] != 0:
            print(f"FAIL: {label} gradlew exited with {res['returncode']}", file=sys.stderr)
            return 1
        if res["executed"] <= 0:
            print(f"FAIL: {label} executed 0 tests", file=sys.stderr)
            return 1
        if res["failures"] > 0 or res["errors"] > 0 or res["skipped"] > 0:
            print(f"FAIL: {label} had failures/errors/skipped: {res}", file=sys.stderr)
            return 1

    if ref_res["cases"] != alt_res["cases"]:
        print("FAIL: reference and alternative case outcomes differ", file=sys.stderr)
        return 1

    stub_after = sha256_file(solution_path)
    if stub_before != stub_after:
        print("FAIL: learner stub hash changed", file=sys.stderr)
        return 1

    java_ver = subprocess.run(["java", "-version"], env=env, capture_output=True, text=True)
    py_ver = sys.version.split()[0]

    summary = {
        "task": "R58-T036",
        "exercise": "crypto-square",
        "learner_stub_sha256": stub_after,
        "reference": ref_res,
        "alternative": alt_res,
        "tool_versions": {
            "python": py_ver,
            "java": java_ver.stderr.strip().splitlines()[0] if java_ver.stderr else java_ver.stdout.strip(),
        },
    }
    (WORK_DIR / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"PASS: reference ({ref_res['executed']} tests) and alternative ({alt_res['executed']} tests) "
        f"passed identically; learner stub untouched ({stub_after[:12]})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
