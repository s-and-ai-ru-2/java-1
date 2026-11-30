#!/usr/bin/env python3
"""Coursework evidence checker for R58-T048 (Baffling Birthdays).

Run from the repository root:
    python3 work/R58-T048/check.py
    python3 work/R58-T048/check.py --include-disabled
    python3 work/R58-T048/check.py --self-test
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


def find_repo_root() -> Path:
    current = Path(__file__).resolve().parent
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists() and (candidate / "config.json").is_file():
            return candidate
    raise RuntimeError(f"Unable to locate repository root from {current}")


def _java_works(env: dict[str, str]) -> bool:
    res = subprocess.run(["java", "-version"], env=env, text=True, capture_output=True, check=False)
    return res.returncode == 0


def detect_java_env() -> dict[str, str]:
    """Discover a working JDK via JAVA_HOME, PATH, or macOS /usr/libexec/java_home."""
    env = os.environ.copy()

    # 1. JAVA_HOME
    java_home = env.get("JAVA_HOME")
    if java_home and (Path(java_home) / "bin" / "java").is_file():
        env["PATH"] = f"{Path(java_home) / 'bin'}:{env.get('PATH', '')}"
        if _java_works(env):
            return env

    # 2. macOS /usr/libexec/java_home (preferred over /usr/bin/java stub)
    if platform.system() == "Darwin" and Path("/usr/libexec/java_home").is_file():
        jh_res = subprocess.run(["/usr/libexec/java_home"], text=True, capture_output=True, check=False)
        if jh_res.returncode == 0:
            detected = jh_res.stdout.strip()
            if detected and (Path(detected) / "bin" / "java").is_file():
                env["JAVA_HOME"] = detected
                env["PATH"] = f"{Path(detected) / 'bin'}:{env.get('PATH', '')}"
                if _java_works(env):
                    return env

    # 3. PATH
    java_on_path = shutil.which("java", path=env.get("PATH"))
    if java_on_path and _java_works(env):
        resolved_bin = Path(java_on_path).resolve().parent
        if resolved_bin.name == "bin" and (resolved_bin / "javac").is_file() and resolved_bin.parent != Path("/usr"):
            env["JAVA_HOME"] = str(resolved_bin.parent)
        return env

    raise RuntimeError(
        "No working JDK found. Checked JAVA_HOME, PATH, and "
        + ("/usr/libexec/java_home (macOS)." if platform.system() == "Darwin" else "system PATH.")
    )


def run_cmd(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def build_fixture_exercise(base_dir: Path) -> Path:
    ex_dir = base_dir / "baffling-birthdays"
    (ex_dir / "src" / "main" / "java").mkdir(parents=True)
    (ex_dir / "src" / "test" / "java").mkdir(parents=True)
    (ex_dir / ".meta" / "src" / "reference" / "java").mkdir(parents=True)
    (ex_dir / "src" / "main" / "java" / "BafflingBirthdays.java").write_text("class BafflingBirthdays {}\n", encoding="utf-8")
    (ex_dir / "src" / "test" / "java" / "BafflingBirthdaysTest.java").write_text("public class BafflingBirthdaysTest {}\n", encoding="utf-8")
    (ex_dir / ".meta" / "src" / "reference" / "java" / "BafflingBirthdays.java").write_text("class BafflingBirthdays {}\n", encoding="utf-8")
    (base_dir / "outside.java").write_text("// outside\n", encoding="utf-8")
    return ex_dir


def parse_junit_xml(results_dir: Path) -> tuple[dict[str, int], list[str]]:
    if not results_dir.is_dir():
        raise AssertionError(f"JUnit report directory missing: {results_dir}")

    xml_files = sorted(results_dir.glob("TEST-*.xml"))
    if not xml_files:
        raise AssertionError(f"No JUnit XML reports found in {results_dir}")

    total = 0
    failures = 0
    errors = 0
    skipped = 0
    test_names: list[str] = []
    for xml_file in xml_files:
        root = ET.parse(xml_file).getroot()
        total += int(root.attrib.get("tests", 0))
        failures += int(root.attrib.get("failures", 0))
        errors += int(root.attrib.get("errors", 0))
        skipped += int(root.attrib.get("skipped", 0))
        for tc in root.findall("testcase"):
            name = tc.attrib.get("name")
            if name:
                test_names.append(name)

    executed = total - skipped
    passed = executed - failures - errors
    counts = {
        "total": total,
        "executed": executed,
        "passed": passed,
        "failed": failures,
        "errors": errors,
        "skipped": skipped,
    }
    return counts, test_names


def validate_junit_counts(counts: dict[str, int], require_all_executed: bool = False) -> None:
    if counts["total"] <= 0 or counts["executed"] <= 0:
        raise AssertionError(f"Zero tests discovered or executed: {counts}")
    if counts["failed"] != 0 or counts["errors"] != 0:
        raise AssertionError(f"Test failures or errors detected: {counts}")
    if require_all_executed and (counts["executed"] != counts["total"] or counts["skipped"] != 0):
        raise AssertionError(f"Expected all tests executed with 0 skipped: {counts}")


def strip_disabled_annotations(test_file: Path) -> None:
    """Remove @Disabled lines only inside a disposable temporary test file."""
    lines = test_file.read_text(encoding="utf-8").splitlines(keepends=True)
    filtered = [line for line in lines if not re.search(r"@Disabled\b", line)]
    test_file.write_text("".join(filtered), encoding="utf-8")


def run_reference_gradle(
    exercise_dir: Path,
    config_data: dict,
    java_env: dict[str, str],
    strip_disabled: bool = False,
) -> tuple[subprocess.CompletedProcess[str], dict[str, int], list[str]]:
    solution_rel = config_data["files"]["solution"][0]
    test_rel = config_data["files"]["test"][0]
    example_rel = config_data["files"]["example"][0]

    with tempfile.TemporaryDirectory(prefix="r58_t048_gradle_") as tmp_gradle:
        scratch_ex = Path(tmp_gradle) / "baffling-birthdays"
        shutil.copytree(exercise_dir, scratch_ex, symlinks=True)

        # Substitute maintained reference into src/main/java ONLY in scratch copy
        shutil.copy2(scratch_ex / example_rel, scratch_ex / solution_rel)
        if strip_disabled:
            strip_disabled_annotations(scratch_ex / test_rel)

        gradle_cmd = ["./gradlew", "test", "--no-daemon"]
        gradle_res = run_cmd(gradle_cmd, scratch_ex, env=java_env)
        if gradle_res.returncode != 0:
            raise AssertionError(
                f"Gradle test failed in scratch copy (rc={gradle_res.returncode}):\n"
                f"{gradle_res.stdout}\n{gradle_res.stderr}"
            )

        counts, test_names = parse_junit_xml(scratch_ex / "build" / "test-results" / "test")
        validate_junit_counts(counts, require_all_executed=strip_disabled)
        return gradle_res, counts, test_names


def run_verify_scratch(scratch_ex: Path) -> int:
    """Internal helper used by --self-test to run Gradle verification on a scratch copy."""
    try:
        java_env = detect_java_env()
        gradle_res = run_cmd(["./gradlew", "test", "--no-daemon"], scratch_ex, env=java_env)
        if gradle_res.returncode != 0:
            print(f"[FAIL] Gradle test failed in scratch copy (rc={gradle_res.returncode})", file=sys.stderr)
            return 1
        counts, _ = parse_junit_xml(scratch_ex / "build" / "test-results" / "test")
        validate_junit_counts(counts, require_all_executed=False)
        return 0
    except Exception as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1


def run_verify_results_dir(results_dir: Path) -> int:
    """Internal helper used by --self-test to validate a JUnit XML results directory."""
    try:
        counts, _ = parse_junit_xml(results_dir)
        validate_junit_counts(counts, require_all_executed=False)
        return 0
    except Exception as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1


def run_self_tests(repo_root: Path, exercise_dir: Path, config_data: dict, work_dir: Path) -> int:
    """Prove check.py exits non-zero for the expected reason on 4 failure modes."""
    solution_rel = config_data["files"]["solution"][0]
    logs: list[str] = []

    with tempfile.TemporaryDirectory(prefix="r58_t048_selftest_") as tmp:
        tmp_path = Path(tmp)

        # Case A: Deliberately broken reference (returns wrong results -> test assertion fails)
        ex_a = tmp_path / "case_a" / "baffling-birthdays"
        shutil.copytree(exercise_dir, ex_a, symlinks=True)
        (ex_a / solution_rel).write_text(
            "import java.time.LocalDate;\n"
            "import java.util.List;\n"
            "class BafflingBirthdays {\n"
            "    boolean sharedBirthday(List<LocalDate> birthdates) { return true; }\n"
            "    List<LocalDate> randomBirthdates(int groupSize) { return List.of(); }\n"
            "    double estimatedProbabilityOfSharedBirthday(int groupSize) { return 0.0; }\n"
            "}\n",
            encoding="utf-8",
        )
        res_a = run_cmd([sys.executable, str(Path(__file__).resolve()), "--verify-scratch", str(ex_a)], repo_root)
        if res_a.returncode == 0 or "Gradle test failed in scratch copy" not in res_a.stderr:
            print(f"[FAIL] Self-test A (broken reference) unexpected result: rc={res_a.returncode}\n{res_a.stderr}", file=sys.stderr)
            return 1
        logs.append(f"=== Case A: Broken reference ===\nReturn code: {res_a.returncode}\nSTDERR:\n{res_a.stderr.strip()}\n")

        # Case B: Zero-test run (XML report with 0 tests)
        res_dir_b = tmp_path / "case_b_xml"
        res_dir_b.mkdir()
        (res_dir_b / "TEST-BafflingBirthdaysTest.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<testsuite name="BafflingBirthdaysTest" tests="0" skipped="0" failures="0" errors="0"></testsuite>\n',
            encoding="utf-8",
        )
        res_b = run_cmd([sys.executable, str(Path(__file__).resolve()), "--verify-results-dir", str(res_dir_b)], repo_root)
        if res_b.returncode == 0 or "Zero tests discovered or executed" not in res_b.stderr:
            print(f"[FAIL] Self-test B (zero-test run) unexpected result: rc={res_b.returncode}\n{res_b.stderr}", file=sys.stderr)
            return 1
        logs.append(f"=== Case B: Zero-test run ===\nReturn code: {res_b.returncode}\nSTDERR:\n{res_b.stderr.strip()}\n")

        # Case C: Non-zero Gradle exit (compile error in reference)
        ex_c = tmp_path / "case_c" / "baffling-birthdays"
        shutil.copytree(exercise_dir, ex_c, symlinks=True)
        (ex_c / solution_rel).write_text("class BafflingBirthdays { BROKEN SYNTAX }\n", encoding="utf-8")
        res_c = run_cmd([sys.executable, str(Path(__file__).resolve()), "--verify-scratch", str(ex_c)], repo_root)
        if res_c.returncode == 0 or "Gradle test failed in scratch copy" not in res_c.stderr:
            print(f"[FAIL] Self-test C (non-zero Gradle exit) unexpected result: rc={res_c.returncode}\n{res_c.stderr}", file=sys.stderr)
            return 1
        logs.append(f"=== Case C: Non-zero Gradle exit (compile error) ===\nReturn code: {res_c.returncode}\nSTDERR:\n{res_c.stderr.strip()}\n")

        # Case D: Missing JUnit report directory
        missing_dir = tmp_path / "case_d_missing_reports"
        res_d = run_cmd([sys.executable, str(Path(__file__).resolve()), "--verify-results-dir", str(missing_dir)], repo_root)
        if res_d.returncode == 0 or "JUnit report directory missing" not in res_d.stderr:
            print(f"[FAIL] Self-test D (missing JUnit report directory) unexpected result: rc={res_d.returncode}\n{res_d.stderr}", file=sys.stderr)
            return 1
        logs.append(f"=== Case D: Missing JUnit report directory ===\nReturn code: {res_d.returncode}\nSTDERR:\n{res_d.stderr.strip()}\n")

    (work_dir / "self-test-results.txt").write_text("\n".join(logs), encoding="utf-8")
    print("R58-T048 check.py --self-test: ALL 4 FAILURE SELF-TESTS PASSED")
    return 0


def update_test_summary(work_dir: Path, default_counts: dict[str, int] | None = None, default_rc: int | None = None, full_counts: dict[str, int] | None = None, full_rc: int | None = None) -> None:
    summary_path = work_dir / "test-summary.txt"
    existing = summary_path.read_text(encoding="utf-8") if summary_path.is_file() else ""

    def fmt_block(title: str, counts: dict[str, int], rc: int) -> str:
        return (
            f"[{title}]\n"
            f"Total tests:    {counts['total']}\n"
            f"Executed tests: {counts['executed']}\n"
            f"Passed tests:   {counts['passed']}\n"
            f"Failed tests:   {counts['failed']}\n"
            f"Errors:         {counts['errors']}\n"
            f"Skipped tests:  {counts['skipped']}\n"
            f"Gradle rc:      {rc}\n"
        )

    blocks: list[str] = []
    if default_counts is not None and default_rc is not None:
        blocks.append(fmt_block("Default run (unmodified BafflingBirthdaysTest.java)", default_counts, default_rc))
    elif "[Default run" in existing:
        m = re.search(r"\[Default run[^\n]*\n(?:[^\n]*\n){7}", existing)
        if m:
            blocks.append(m.group(0).strip() + "\n")

    if full_counts is not None and full_rc is not None:
        blocks.append(fmt_block("Full-suite run (--include-disabled)", full_counts, full_rc))
    elif "[Full-suite run" in existing:
        m = re.search(r"\[Full-suite run[^\n]*\n(?:[^\n]*\n){7}", existing)
        if m:
            blocks.append(m.group(0).strip() + "\n")

    summary_path.write_text("\n".join(blocks), encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="R58-T048 coursework verification script.")
    parser.add_argument("--include-disabled", action="store_true", help="Run full test suite in a separate scratch copy with @Disabled stripped.")
    parser.add_argument("--self-test", action="store_true", help="Run failure self-tests in scratch copies.")
    parser.add_argument("--verify-scratch", type=Path, default=None, help=argparse.SUPPRESS)
    parser.add_argument("--verify-results-dir", type=Path, default=None, help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.verify_scratch is not None:
        return run_verify_scratch(args.verify_scratch)
    if args.verify_results_dir is not None:
        return run_verify_results_dir(args.verify_results_dir)

    repo_root = find_repo_root()
    work_dir = repo_root / "work" / "R58-T048"
    checker_script = repo_root / "tools" / "course_checks" / "r58-t048.py"
    exercise_dir = repo_root / "exercises" / "practice" / "baffling-birthdays"
    config_path = exercise_dir / ".meta" / "config.json"
    maintenance_doc = repo_root / "docs" / "maintenance" / "baffling-birthdays.md"

    for required in (checker_script, exercise_dir, config_path, maintenance_doc):
        if not required.exists():
            print(f"[FAIL] Required path missing: {required}", file=sys.stderr)
            return 1

    try:
        java_env = detect_java_env()
    except RuntimeError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1

    config_data = json.loads(config_path.read_text(encoding="utf-8"))

    if args.self_test:
        rc = run_self_tests(repo_root, exercise_dir, config_data, work_dir)
        git_ex_status = run_cmd(["git", "status", "--porcelain", "--", "exercises/practice/baffling-birthdays"], repo_root)
        if git_ex_status.returncode != 0 or git_ex_status.stdout.strip() != "":
            print(f"[FAIL] Exercise working tree was modified:\n{git_ex_status.stdout}", file=sys.stderr)
            return 1
        return rc

    if args.include_disabled:
        try:
            gradle_res, full_counts, test_names = run_reference_gradle(
                exercise_dir, config_data, java_env, strip_disabled=True
            )
        except AssertionError as exc:
            print(f"[FAIL] Full-suite run failed: {exc}", file=sys.stderr)
            return 1

        git_ex_status = run_cmd(["git", "status", "--porcelain", "--", "exercises/practice/baffling-birthdays"], repo_root)
        if git_ex_status.returncode != 0 or git_ex_status.stdout.strip() != "":
            print(f"[FAIL] Exercise working tree was modified:\n{git_ex_status.stdout}", file=sys.stderr)
            return 1

        names_block = "\n".join(f"  - {name}" for name in test_names)
        (work_dir / "full-suite-results.txt").write_text(
            "Command: ./gradlew test --no-daemon (in separate temporary copy with @Disabled stripped)\n"
            f"Return code: {gradle_res.returncode}\n"
            f"Counts: total={full_counts['total']}, executed={full_counts['executed']}, "
            f"passed={full_counts['passed']}, failed={full_counts['failed']}, "
            f"errors={full_counts['errors']}, skipped={full_counts['skipped']}\n\n"
            f"Executed tests ({len(test_names)}):\n{names_block}\n\n"
            f"STDOUT:\n{gradle_res.stdout}\n"
            f"STDERR:\n{gradle_res.stderr}\n",
            encoding="utf-8",
        )
        update_test_summary(work_dir, full_counts=full_counts, full_rc=gradle_res.returncode)
        print("R58-T048 check.py --include-disabled: ALL ASSERTIONS PASSED")
        print(f"Full-suite JUnit summary: {full_counts}")
        return 0

    # Default run: tool versions, reusable checker, real config, 3 invalid fixtures, unmodified Gradle run
    java_ver = run_cmd(["java", "-version"], repo_root, env=java_env)
    javac_ver = run_cmd(["javac", "-version"], repo_root, env=java_env)
    gradle_ver = run_cmd(["./gradlew", "--version", "--no-daemon"], exercise_dir, env=java_env)
    tool_versions_text = (
        f"OS: {platform.platform()}\n"
        f"Python: {sys.version.splitlines()[0]}\n"
        f"JAVA_HOME: {java_env.get('JAVA_HOME', '(resolved from PATH)')}\n\n"
        f"java -version (rc={java_ver.returncode}):\n{java_ver.stderr or java_ver.stdout}\n"
        f"javac -version (rc={javac_ver.returncode}):\n{javac_ver.stdout or javac_ver.stderr}\n"
        f"./gradlew --version (rc={gradle_ver.returncode}):\n{gradle_ver.stdout}\n"
    )
    (work_dir / "tool-versions.txt").write_text(tool_versions_text, encoding="utf-8")

    reusable_cmd = [sys.executable, str(checker_script)]
    reusable_res = run_cmd(reusable_cmd, repo_root)
    if reusable_res.returncode != 0:
        print(f"[FAIL] Reusable checker failed (rc={reusable_res.returncode}):\n{reusable_res.stderr}", file=sys.stderr)
        return 1

    real_cfg_cmd = [sys.executable, str(checker_script), "--skip-fixtures"]
    real_cfg_res = run_cmd(real_cfg_cmd, repo_root)
    if real_cfg_res.returncode != 0:
        print(f"[FAIL] Real configuration check failed:\n{real_cfg_res.stderr}", file=sys.stderr)
        return 1
    (work_dir / "config-validation.txt").write_text(
        f"Command: {' '.join(real_cfg_cmd)}\nReturn code: {real_cfg_res.returncode}\n\n"
        f"STDOUT:\n{real_cfg_res.stdout}\nSTDERR:\n{real_cfg_res.stderr}\n",
        encoding="utf-8",
    )

    fixture_logs: list[str] = []
    with tempfile.TemporaryDirectory(prefix="r58_t048_check_fixtures_") as tmp:
        tmp_path = Path(tmp)
        cases = [
            (
                "missing_reference",
                {
                    "files": {
                        "solution": ["src/main/java/BafflingBirthdays.java"],
                        "test": ["src/test/java/BafflingBirthdaysTest.java"],
                        "example": [".meta/src/reference/java/MissingReference.java"],
                    }
                },
                ("category=missing_file", "role=example"),
            ),
            (
                "missing_test",
                {
                    "files": {
                        "solution": ["src/main/java/BafflingBirthdays.java"],
                        "test": ["src/test/java/MissingTest.java"],
                        "example": [".meta/src/reference/java/BafflingBirthdays.java"],
                    }
                },
                ("category=missing_file", "role=test"),
            ),
            (
                "outside_exercise",
                {
                    "files": {
                        "solution": ["../outside.java"],
                        "test": ["src/test/java/BafflingBirthdaysTest.java"],
                        "example": [".meta/src/reference/java/BafflingBirthdays.java"],
                    }
                },
                ("category=path_traversal", "role=solution"),
            ),
        ]

        for name, payload, expected_tokens in cases:
            ex_dir = build_fixture_exercise(tmp_path / name)
            cfg_file = ex_dir / ".meta" / "config.json"
            cfg_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            cmd = [
                sys.executable,
                str(checker_script),
                "--exercise-dir",
                str(ex_dir),
                "--config",
                str(cfg_file),
                "--skip-fixtures",
            ]
            res = run_cmd(cmd, repo_root)
            if res.returncode == 0:
                print(f"[FAIL] Fixture '{name}' unexpectedly returned 0", file=sys.stderr)
                return 1
            combined = res.stdout + "\n" + res.stderr
            for tok in expected_tokens:
                if tok not in combined:
                    print(f"[FAIL] Fixture '{name}' missing expected token '{tok}' in output:\n{combined}", file=sys.stderr)
                    return 1
            fixture_logs.append(
                f"=== Fixture: {name} ===\n"
                f"Return code: {res.returncode}\n"
                f"Expected tokens: {', '.join(expected_tokens)}\n"
                f"STDERR:\n{res.stderr.strip()}\n"
            )

    (work_dir / "invalid-fixtures.txt").write_text("\n".join(fixture_logs), encoding="utf-8")

    try:
        gradle_res, counts, _ = run_reference_gradle(exercise_dir, config_data, java_env, strip_disabled=False)
    except AssertionError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1

    (work_dir / "reference-test-output.txt").write_text(
        "Command: ./gradlew test --no-daemon (in temporary copy)\n"
        f"Return code: {gradle_res.returncode}\n\n"
        f"STDOUT:\n{gradle_res.stdout}\n"
        f"STDERR:\n{gradle_res.stderr}\n",
        encoding="utf-8",
    )

    git_ex_status = run_cmd(["git", "status", "--porcelain", "--", "exercises/practice/baffling-birthdays"], repo_root)
    if git_ex_status.returncode != 0 or git_ex_status.stdout.strip() != "":
        print(f"[FAIL] Exercise working tree was modified:\n{git_ex_status.stdout}", file=sys.stderr)
        return 1

    (work_dir / "test-inputs.txt").write_text(
        "1. python3 tools/course_checks/r58-t048.py\n"
        "2. python3 tools/course_checks/r58-t048.py --skip-fixtures\n"
        "3. Invalid fixture 1: missing reference (.meta/src/reference/java/MissingReference.java)\n"
        "4. Invalid fixture 2: missing test (src/test/java/MissingTest.java)\n"
        "5. Invalid fixture 3: outside-exercise path (../outside.java)\n"
        "6. Default run: temporary copy ./gradlew test --no-daemon with files.example[0] copied over files.solution[0]\n"
        "7. Full-suite run (--include-disabled): separate temporary copy with @Disabled stripped\n"
        "8. Failure self-tests (--self-test): 4 scratch failure cases\n",
        encoding="utf-8",
    )

    update_test_summary(work_dir, default_counts=counts, default_rc=gradle_res.returncode)

    (work_dir / "actual-results.txt").write_text(
        "Actual Results for R58-T048\n\n"
        f"1. Reusable checker return code: {reusable_res.returncode}\n"
        f"2. Real config check return code: {real_cfg_res.returncode}\n"
        "3. Invalid fixtures: all 3 returned non-zero with expected error categories and roles.\n"
        f"4. Reference-based Gradle run return code: {gradle_res.returncode}\n"
        f"5. JUnit XML counts (default): total={counts['total']}, executed={counts['executed']}, "
        f"passed={counts['passed']}, failed={counts['failed']}, errors={counts['errors']}, skipped={counts['skipped']}\n"
        "6. Working-tree preservation: exercises/practice/baffling-birthdays git status is clean.\n"
        "7. Overall verdict: ALL ASSERTIONS PASSED\n",
        encoding="utf-8",
    )

    print("R58-T048 check.py: ALL ASSERTIONS PASSED")
    print(f"JUnit summary: {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
