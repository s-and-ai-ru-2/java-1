#!/usr/bin/env python3
"""Coursework verification checker for R58-T049 (Hello World isolated reference runner).

Run from the repository root:
    python3 work/R58-T049/check.py
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from typing import Dict, List, Tuple


def find_repo_root() -> Path:
    current = Path(__file__).resolve().parent
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists() and (candidate / "config.json").is_file():
            return candidate
    raise RuntimeError(f"Unable to locate repository root from {current}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_hashes(files: Dict[str, Path]) -> Dict[str, str]:
    return {label: sha256_file(path) for label, path in files.items()}


def compare_hashes(
    scenario_name: str,
    before: Dict[str, str],
    after: Dict[str, str],
    files: Dict[str, Path],
) -> Tuple[bool, List[str]]:
    lines = [f"=== {scenario_name} ==="]
    all_match = True
    for label, path in files.items():
        b_hash = before[label]
        a_hash = after[label]
        matched = b_hash == a_hash
        if not matched:
            all_match = False
        lines.append(f"  {label}: {path}")
        lines.append(f"    before: {b_hash}")
        lines.append(f"    after:  {a_hash}")
        lines.append(f"    status: {'UNCHANGED' if matched else 'CHANGED!'}")
    return all_match, lines


def detect_java_env() -> Dict[str, str]:
    env = os.environ.copy()

    def try_home(candidate: Path) -> Dict[str, str] | None:
        if (candidate / "bin" / "java").is_file() and (candidate / "bin" / "javac").is_file():
            trial = env.copy()
            trial["JAVA_HOME"] = str(candidate)
            trial["PATH"] = f"{candidate / 'bin'}:{trial.get('PATH', '')}"
            res = subprocess.run(["java", "-version"], env=trial, text=True, capture_output=True, check=False)
            if res.returncode == 0:
                return trial
        return None

    if env.get("JAVA_HOME"):
        found = try_home(Path(env["JAVA_HOME"]))
        if found:
            return found

    if platform.system() == "Darwin":
        if Path("/usr/libexec/java_home").is_file():
            res = subprocess.run(["/usr/libexec/java_home"], text=True, capture_output=True, check=False)
            if res.returncode == 0 and res.stdout.strip():
                found = try_home(Path(res.stdout.strip()))
                if found:
                    return found
        for jvm_root in (
            Path("/Library/Java/JavaVirtualMachines"),
            Path.home() / "Library" / "Java" / "JavaVirtualMachines",
        ):
            if jvm_root.is_dir():
                for jdk_dir in sorted(jvm_root.iterdir(), reverse=True):
                    found = try_home(jdk_dir / "Contents" / "Home")
                    if found:
                        return found

    return env


def collect_tool_versions(repo_root: Path, exercise_dir: Path, java_env: Dict[str, str]) -> str:
    lines = [
        f"OS: {platform.platform()}",
        f"Python: {sys.version.splitlines()[0]}",
        f"JAVA_HOME: {java_env.get('JAVA_HOME', '<unset>')}",
        "",
    ]
    for label, cmd, cwd in (
        ("java -version", ["java", "-version"], repo_root),
        ("javac -version", ["javac", "-version"], repo_root),
        ("./gradlew --version", ["./gradlew", "--version"], exercise_dir),
    ):
        res = subprocess.run(cmd, cwd=str(cwd), env=java_env, text=True, capture_output=True, check=False)
        lines.append(f"{label} (rc={res.returncode}):")
        combined = (res.stdout + res.stderr).strip()
        lines.append(combined)
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    repo_root = find_repo_root()
    work_dir = repo_root / "work" / "R58-T049"
    work_dir.mkdir(parents=True, exist_ok=True)

    runner_script = repo_root / "tools" / "course_checks" / "r58-t049.py"
    exercise_dir = repo_root / "exercises" / "practice" / "hello-world"
    config_path = exercise_dir / ".meta" / "config.json"
    config_data = json.loads(config_path.read_text(encoding="utf-8"))

    protected_files: Dict[str, Path] = {
        "learner_solution": exercise_dir / config_data["files"]["solution"][0],
        "test_file": exercise_dir / config_data["files"]["test"][0],
        "maintained_reference": exercise_dir / config_data["files"]["example"][0],
        "config_json": config_path,
    }

    java_env = detect_java_env()
    (work_dir / "tool-versions.txt").write_text(
        collect_tool_versions(repo_root, exercise_dir, java_env),
        encoding="utf-8",
    )

    test_inputs_lines = [
        "Repository root: " + str(repo_root),
        "Runner script: tools/course_checks/r58-t049.py",
        "Exercise directory: exercises/practice/hello-world",
        "Protected files:",
        *[f"  - {k}: {v.relative_to(repo_root)}" for k, v in protected_files.items()],
        "",
        "Scenarios:",
        "  A. Real maintained reference (.meta/src/reference/java/Greeter.java)",
        "  B. Deliberately failing reference (compiles cleanly, returns 'Hello, Wrong World!')",
        "  C. Empty test selection (Gradle filter includeTestsMatching 'NonExistentGreeterTest*' with failOnNoMatchingTests=false)",
        "  D. Interrupted run (SIGINT sent while runner is active in temporary directory)",
    ]
    (work_dir / "test-inputs.txt").write_text("\n".join(test_inputs_lines) + "\n", encoding="utf-8")

    expected_results = {
        "real_reference": {"returncode": 0, "total": 1, "executed": 1, "passed": 1, "failed": 0, "errors": 0, "skipped": 0},
        "failing_reference": {"returncode_nonzero": True, "failed_count": 1},
        "empty_test_selection": {"returncode_nonzero": True, "zero_tests_detected": True},
        "interrupted_run": {"returncode_nonzero": True, "temp_cleaned": True},
        "hashes_unchanged": True,
        "cleanup_verified": True,
    }
    (work_dir / "expected-results.txt").write_text(json.dumps(expected_results, indent=2) + "\n", encoding="utf-8")

    initial_hashes = snapshot_hashes(protected_files)
    hash_report_lines: List[str] = []
    cleanup_lines: List[str] = []
    assertions_ok = True
    failure_messages: List[str] = []
    actual_results: Dict[str, object] = {}

    with tempfile.TemporaryDirectory(prefix="r58_t049_check_harness_") as harness_tmp:
        harness_path = Path(harness_tmp)

        # ------------------------------------------------------------------
        # Scenario A: Real maintained reference
        # ------------------------------------------------------------------
        before_a = snapshot_hashes(protected_files)
        temp_parent_a = harness_path / "temp_parent_a"
        cmd_a = [sys.executable, str(runner_script), "--temp-parent", str(temp_parent_a), "--json"]
        res_a = subprocess.run(cmd_a, cwd=str(repo_root), text=True, capture_output=True, check=False)
        after_a = snapshot_hashes(protected_files)
        ok_a_hash, lines_a = compare_hashes("Scenario A: Real reference", before_a, after_a, protected_files)
        hash_report_lines.extend(lines_a)
        if not ok_a_hash:
            assertions_ok = False
            failure_messages.append("Hash mismatch detected in Scenario A (Real reference).")

        remaining_a = list(temp_parent_a.iterdir()) if temp_parent_a.exists() else []
        cleanup_a_ok = len(remaining_a) == 0
        cleanup_lines.append(f"Scenario A temp_parent={temp_parent_a} remaining_entries={len(remaining_a)} status={'CLEAN' if cleanup_a_ok else 'LEAKED'}")
        if not cleanup_a_ok:
            assertions_ok = False
            failure_messages.append(f"Scenario A leaked temp entries: {remaining_a}")

        (work_dir / "real-reference-output.txt").write_text(
            f"Command: {' '.join(cmd_a)}\nReturn code: {res_a.returncode}\n\nSTDOUT:\n{res_a.stdout}\nSTDERR:\n{res_a.stderr}",
            encoding="utf-8",
        )

        if res_a.returncode != 0:
            assertions_ok = False
            failure_messages.append(f"Scenario A failed with rc={res_a.returncode}: {res_a.stderr}")
            actual_results["real_reference"] = {"returncode": res_a.returncode, "error": res_a.stderr.strip()}
        else:
            parsed_a = json.loads(res_a.stdout)
            s_a = parsed_a["summary"]
            actual_results["real_reference"] = {
                "returncode": res_a.returncode,
                "total": s_a["total"],
                "executed": s_a["executed"],
                "passed": s_a["passed"],
                "failed": s_a["failed"],
                "errors": s_a["errors"],
                "skipped": s_a["skipped"],
            }
            if (
                s_a["total"] != 1
                or s_a["executed"] != 1
                or s_a["passed"] != 1
                or s_a["failed"] != 0
                or s_a["errors"] != 0
                or s_a["skipped"] != 0
            ):
                assertions_ok = False
                failure_messages.append(f"Scenario A test counts mismatch: {s_a}")

        # ------------------------------------------------------------------
        # Scenario B: Deliberately failing reference
        # ------------------------------------------------------------------
        wrong_ref = harness_path / "WrongGreeter.java"
        wrong_ref.write_text(
            'class Greeter {\n\n    String getGreeting() {\n        return "Hello, Wrong World!";\n    }\n\n}\n',
            encoding="utf-8",
        )
        before_b = snapshot_hashes(protected_files)
        temp_parent_b = harness_path / "temp_parent_b"
        cmd_b = [
            sys.executable,
            str(runner_script),
            "--reference-override",
            str(wrong_ref),
            "--temp-parent",
            str(temp_parent_b),
        ]
        res_b = subprocess.run(cmd_b, cwd=str(repo_root), text=True, capture_output=True, check=False)
        after_b = snapshot_hashes(protected_files)
        ok_b_hash, lines_b = compare_hashes("Scenario B: Deliberately failing reference", before_b, after_b, protected_files)
        hash_report_lines.extend(lines_b)
        if not ok_b_hash:
            assertions_ok = False
            failure_messages.append("Hash mismatch detected in Scenario B (Failing reference).")

        remaining_b = list(temp_parent_b.iterdir()) if temp_parent_b.exists() else []
        cleanup_b_ok = len(remaining_b) == 0
        cleanup_lines.append(f"Scenario B temp_parent={temp_parent_b} remaining_entries={len(remaining_b)} status={'CLEAN' if cleanup_b_ok else 'LEAKED'}")
        if not cleanup_b_ok:
            assertions_ok = False
            failure_messages.append(f"Scenario B leaked temp entries: {remaining_b}")

        (work_dir / "failing-reference-output.txt").write_text(
            f"Temporary wrong reference:\n{wrong_ref.read_text(encoding='utf-8')}\n"
            f"Command: {' '.join(cmd_b)}\nReturn code: {res_b.returncode}\n\nSTDOUT:\n{res_b.stdout}\nSTDERR:\n{res_b.stderr}",
            encoding="utf-8",
        )

        has_failed_1 = "failed=1" in res_b.stderr
        actual_results["failing_reference"] = {
            "returncode": res_b.returncode,
            "returncode_nonzero": res_b.returncode != 0,
            "failed_count_1_detected": has_failed_1,
        }
        if res_b.returncode == 0 or not has_failed_1:
            assertions_ok = False
            failure_messages.append(
                f"Scenario B did not fail as expected (rc={res_b.returncode}, failed=1 detected={has_failed_1})."
            )

        # ------------------------------------------------------------------
        # Scenario C: Empty test selection (Gradle exits 0, 0 tests executed)
        # ------------------------------------------------------------------
        empty_ex_dir = harness_path / "empty-hello-world"
        shutil.copytree(exercise_dir, empty_ex_dir, symlinks=False, ignore=shutil.ignore_patterns("build", ".gradle"))
        build_gradle = empty_ex_dir / "build.gradle"
        orig_gradle = build_gradle.read_text(encoding="utf-8")
        patched_gradle = re.sub(
            r"useJUnitPlatform\(\)",
            'useJUnitPlatform()\n    filter {\n        includeTestsMatching "NonExistentGreeterTest*"\n        failOnNoMatchingTests = false\n    }',
            orig_gradle,
            count=1,
        )
        build_gradle.write_text(patched_gradle, encoding="utf-8")

        before_c = snapshot_hashes(protected_files)
        temp_parent_c = harness_path / "temp_parent_c"
        cmd_c = [
            sys.executable,
            str(runner_script),
            "--exercise-dir",
            str(empty_ex_dir),
            "--temp-parent",
            str(temp_parent_c),
        ]
        res_c = subprocess.run(cmd_c, cwd=str(repo_root), text=True, capture_output=True, check=False)
        after_c = snapshot_hashes(protected_files)
        ok_c_hash, lines_c = compare_hashes("Scenario C: Empty test selection", before_c, after_c, protected_files)
        hash_report_lines.extend(lines_c)
        if not ok_c_hash:
            assertions_ok = False
            failure_messages.append("Hash mismatch detected in Scenario C (Empty test selection).")

        remaining_c = list(temp_parent_c.iterdir()) if temp_parent_c.exists() else []
        cleanup_c_ok = len(remaining_c) == 0
        cleanup_lines.append(f"Scenario C temp_parent={temp_parent_c} remaining_entries={len(remaining_c)} status={'CLEAN' if cleanup_c_ok else 'LEAKED'}")
        if not cleanup_c_ok:
            assertions_ok = False
            failure_messages.append(f"Scenario C leaked temp entries: {remaining_c}")

        (work_dir / "empty-test-output.txt").write_text(
            f"Selection mechanism: temporary build.gradle filter includeTestsMatching 'NonExistentGreeterTest*' with failOnNoMatchingTests = false\n"
            f"Command: {' '.join(cmd_c)}\nReturn code: {res_c.returncode}\n\nSTDOUT:\n{res_c.stdout}\nSTDERR:\n{res_c.stderr}",
            encoding="utf-8",
        )

        zero_tests_detected = (
            ("category=zero_tests" in res_c.stderr and "Zero tests executed" in res_c.stderr)
            or ("category=missing_reports" in res_c.stderr and "No JUnit XML report files found" in res_c.stderr)
        )
        actual_results["empty_test_selection"] = {
            "returncode": res_c.returncode,
            "returncode_nonzero": res_c.returncode != 0,
            "zero_tests_detected": zero_tests_detected,
        }
        if res_c.returncode == 0 or not zero_tests_detected:
            assertions_ok = False
            failure_messages.append(
                f"Scenario C did not fail for zero tests (rc={res_c.returncode}, zero_tests_detected={zero_tests_detected})."
            )

        # ------------------------------------------------------------------
        # Scenario D: Interrupted run cleanup
        # ------------------------------------------------------------------
        before_d = snapshot_hashes(protected_files)
        temp_parent_d = harness_path / "temp_parent_d"
        temp_parent_d.mkdir(parents=True, exist_ok=True)
        cmd_d = [sys.executable, str(runner_script), "--temp-parent", str(temp_parent_d)]
        proc_d = subprocess.Popen(
            cmd_d,
            cwd=str(repo_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        saw_temp_dir = False
        deadline = time.monotonic() + 20.0
        while time.monotonic() < deadline:
            if proc_d.poll() is not None:
                break
            entries = list(temp_parent_d.glob("r58_t049_*"))
            if entries:
                saw_temp_dir = True
                time.sleep(0.3)
                break
            time.sleep(0.05)

        proc_d.send_signal(signal.SIGINT)
        stdout_d, stderr_d = proc_d.communicate(timeout=20)
        rc_d = proc_d.returncode

        after_d = snapshot_hashes(protected_files)
        ok_d_hash, lines_d = compare_hashes("Scenario D: Interrupted run", before_d, after_d, protected_files)
        hash_report_lines.extend(lines_d)
        if not ok_d_hash:
            assertions_ok = False
            failure_messages.append("Hash mismatch detected in Scenario D (Interrupted run).")

        remaining_d = list(temp_parent_d.iterdir()) if temp_parent_d.exists() else []
        cleanup_d_ok = len(remaining_d) == 0
        cleanup_lines.append(
            f"Scenario D temp_parent={temp_parent_d} saw_temp_dir={saw_temp_dir} "
            f"remaining_entries={len(remaining_d)} status={'CLEAN' if cleanup_d_ok else 'LEAKED'}"
        )
        if not cleanup_d_ok:
            assertions_ok = False
            failure_messages.append(f"Scenario D leaked temp entries after SIGINT: {remaining_d}")

        (work_dir / "interruption-test.txt").write_text(
            f"Command: {' '.join(cmd_d)}\nObserved temp dir created before SIGINT: {saw_temp_dir}\n"
            f"Return code after SIGINT: {rc_d}\nRemaining temp entries: {len(remaining_d)}\n\n"
            f"STDOUT:\n{stdout_d}\nSTDERR:\n{stderr_d}",
            encoding="utf-8",
        )

        actual_results["interrupted_run"] = {
            "returncode": rc_d,
            "returncode_nonzero": rc_d != 0,
            "saw_temp_dir": saw_temp_dir,
            "temp_cleaned": cleanup_d_ok,
        }
        if rc_d == 0 or not saw_temp_dir or not cleanup_d_ok:
            assertions_ok = False
            failure_messages.append(
                f"Scenario D interruption check failed (rc={rc_d}, saw_temp_dir={saw_temp_dir}, cleanup_ok={cleanup_d_ok})."
            )

    # Overall before/after hash check
    final_hashes = snapshot_hashes(protected_files)
    ok_overall, lines_overall = compare_hashes("Overall: Checker start vs end", initial_hashes, final_hashes, protected_files)
    hash_report_lines.extend(lines_overall)
    if not ok_overall:
        assertions_ok = False
        failure_messages.append("Overall hash mismatch detected between start and end of check.py.")

    actual_results["hashes_unchanged"] = ok_overall
    actual_results["cleanup_verified"] = all("status=CLEAN" in line for line in cleanup_lines)

    (work_dir / "hashes-before-after.txt").write_text("\n".join(hash_report_lines) + "\n", encoding="utf-8")
    (work_dir / "cleanup-verification.txt").write_text("\n".join(cleanup_lines) + "\n", encoding="utf-8")
    (work_dir / "actual-results.txt").write_text(json.dumps(actual_results, indent=2) + "\n", encoding="utf-8")

    summary_lines = [
        f"Overall status: {'PASS' if assertions_ok else 'FAIL'}",
        f"Scenario A (Real reference): rc={actual_results['real_reference'].get('returncode')} counts={actual_results['real_reference']}",
        f"Scenario B (Failing reference): {actual_results['failing_reference']}",
        f"Scenario C (Empty test selection): {actual_results['empty_test_selection']}",
        f"Scenario D (Interrupted run): {actual_results['interrupted_run']}",
        f"Hashes unchanged: {actual_results['hashes_unchanged']}",
        f"Cleanup verified: {actual_results['cleanup_verified']}",
    ]
    if failure_messages:
        summary_lines.append("Failures:")
        summary_lines.extend(f"  - {msg}" for msg in failure_messages)
    (work_dir / "test-summary.txt").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")

    print("\n".join(summary_lines))
    return 0 if assertions_ok else 1


if __name__ == "__main__":
    sys.exit(main())
