#!/usr/bin/env python3
"""Isolated reference test runner for Hello World (R58-T049).

Usage:
    python3 tools/course_checks/r58-t049.py
    python3 tools/course_checks/r58-t049.py --exercise-dir exercises/practice/hello-world
    python3 tools/course_checks/r58-t049.py --timeout 120

This runner:
1. Resolves the repository root and `exercises/practice/hello-world`.
2. Parses `.meta/config.json` and validates `solution`, `test`, `example`, and
   optional `editor` / `invalidator` paths for safety and existence.
3. Verifies `.meta/src/reference/java/Greeter.java`.
4. Copies the complete exercise (including hidden directories like `.meta` and
   `.docs`) into an isolated temporary directory, excluding stale `build/`.
5. Substitutes the reference implementation into the temporary copy's
   `src/main/java` location only (never modifying the real learner files).
6. Runs `./gradlew test` inside the temporary directory, handling timeouts and
   signals cleanly.
7. Parses JUnit XML reports from `build/test-results/test/TEST-*.xml`.
8. Fails if Gradle exits non-zero, no reports exist, zero tests are executed,
   or any test fails or errors.
9. Cleans up the temporary directory in a `try/finally` block.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Tuple
import xml.etree.ElementTree as ET


REQUIRED_ROLES = ("solution", "test", "example")
OPTIONAL_ROLES = ("editor", "invalidator")
ALLOWED_ROLES = set(REQUIRED_ROLES) | set(OPTIONAL_ROLES)

EXPECTED_REFERENCE_RELPATH = ".meta/src/reference/java/Greeter.java"


class RunnerError(Exception):
    """Structured error raised by the isolated reference runner."""

    def __init__(self, category: str, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.category = category
        self.exit_code = exit_code


@dataclass
class JUnitSummary:
    report_files: List[str]
    total: int
    executed: int
    passed: int
    failed: int
    errors: int
    skipped: int


def find_repo_root(start: Optional[Path] = None) -> Path:
    """Locate the repository root by searching upward for `.git` and `config.json`."""
    current = (start or Path(__file__)).resolve()
    if current.is_file():
        current = current.parent
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists() and (candidate / "config.json").is_file():
            return candidate
    raise RunnerError("repo_root", f"Could not locate repository root from {current}")


def validate_relative_path(raw_path: Any, role: str, exercise_root: Path) -> Path:
    """Validate and resolve an exercise-relative POSIX path inside `exercise_root`."""
    if not isinstance(raw_path, str) or not raw_path.strip() or raw_path != raw_path.strip():
        raise RunnerError(
            "invalid_config",
            f"Role '{role}' contains an empty or whitespace-padded path: {raw_path!r}",
        )

    if "\\" in raw_path:
        raise RunnerError(
            "invalid_path",
            f"Role '{role}' path '{raw_path}' uses backslash separators",
        )

    posix_path = PurePosixPath(raw_path)
    win_path = PureWindowsPath(raw_path)
    if posix_path.is_absolute() or win_path.is_absolute() or raw_path.startswith("/"):
        raise RunnerError(
            "outside_exercise",
            f"Role '{role}' path '{raw_path}' must be exercise-relative, not absolute",
        )

    if ".." in posix_path.parts:
        raise RunnerError(
            "path_traversal",
            f"Role '{role}' path '{raw_path}' contains parent traversal ('..')",
        )

    resolved_root = exercise_root.resolve()
    candidate = exercise_root / posix_path
    try:
        resolved_candidate = candidate.resolve(strict=False)
    except OSError as exc:
        raise RunnerError(
            "invalid_path",
            f"Role '{role}' path '{raw_path}' could not be resolved: {exc}",
        ) from exc

    try:
        resolved_candidate.relative_to(resolved_root)
    except ValueError as exc:
        raise RunnerError(
            "outside_exercise",
            f"Role '{role}' path '{raw_path}' resolves outside exercise directory ({resolved_candidate})",
        ) from exc

    if not resolved_candidate.exists():
        raise RunnerError(
            "missing_file",
            f"Role '{role}' path '{raw_path}' does not exist at {resolved_candidate}",
        )

    if not resolved_candidate.is_file():
        raise RunnerError(
            "not_a_file",
            f"Role '{role}' path '{raw_path}' is not a regular file at {resolved_candidate}",
        )

    return resolved_candidate


def load_and_validate_config(exercise_dir: Path) -> Dict[str, List[Path]]:
    """Parse `<exercise_dir>/.meta/config.json` and validate its `files` map."""
    if not exercise_dir.is_dir():
        raise RunnerError("missing_exercise", f"Exercise directory does not exist: {exercise_dir}")

    config_path = exercise_dir / ".meta" / "config.json"
    if not config_path.is_file():
        raise RunnerError("missing_config", f"Exercise config not found: {config_path}")

    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RunnerError("invalid_json", f"Invalid JSON in {config_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise RunnerError("invalid_config", f"Expected JSON object in {config_path}")

    files_obj = data.get("files")
    if not isinstance(files_obj, dict):
        raise RunnerError("invalid_config", f"Missing or invalid 'files' object in {config_path}")

    unknown_roles = sorted(set(files_obj.keys()) - ALLOWED_ROLES)
    if unknown_roles:
        raise RunnerError(
            "invalid_config",
            f"Unexpected role(s) in {config_path} 'files': {', '.join(unknown_roles)}",
        )

    for role in REQUIRED_ROLES:
        if role not in files_obj:
            raise RunnerError("missing_role", f"Required role '{role}' missing from {config_path}")

    resolved_roles: Dict[str, List[Path]] = {}
    for role, raw_list in files_obj.items():
        if not isinstance(raw_list, list) or not raw_list:
            raise RunnerError(
                "invalid_config",
                f"Role '{role}' in {config_path} must be a non-empty list of paths",
            )
        resolved_roles[role] = [validate_relative_path(item, role, exercise_dir) for item in raw_list]

    # Independently verify maintained reference file exists inside exercise_dir.
    maintained_ref = validate_relative_path(EXPECTED_REFERENCE_RELPATH, "maintained_reference", exercise_dir)
    if maintained_ref not in resolved_roles["example"]:
        raise RunnerError(
            "reference_mismatch",
            f"Maintained reference {EXPECTED_REFERENCE_RELPATH} is not listed in files.example",
        )

    return resolved_roles


def _java_works(env: Dict[str, str]) -> bool:
    try:
        res = subprocess.run(
            ["java", "-version"],
            env=env,
            text=True,
            capture_output=True,
            check=False,
            timeout=15,
        )
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def detect_java_env() -> Dict[str, str]:
    """Build an environment dictionary with a working JDK on PATH and JAVA_HOME."""
    env = os.environ.copy()

    def try_home(candidate: Path) -> Optional[Dict[str, str]]:
        java_bin = candidate / "bin" / "java"
        javac_bin = candidate / "bin" / "javac"
        if java_bin.is_file() and javac_bin.is_file():
            trial = env.copy()
            trial["JAVA_HOME"] = str(candidate)
            trial["PATH"] = f"{candidate / 'bin'}:{trial.get('PATH', '')}"
            if _java_works(trial):
                return trial
        return None

    java_home = env.get("JAVA_HOME")
    if java_home:
        found = try_home(Path(java_home))
        if found:
            return found

    if platform.system() == "Darwin":
        if Path("/usr/libexec/java_home").is_file():
            jh_res = subprocess.run(["/usr/libexec/java_home"], text=True, capture_output=True, check=False)
            if jh_res.returncode == 0 and jh_res.stdout.strip():
                found = try_home(Path(jh_res.stdout.strip()))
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

        homebrew_openjdk = Path("/opt/homebrew/opt")
        if homebrew_openjdk.is_dir():
            for pkg in sorted(homebrew_openjdk.glob("openjdk*"), reverse=True):
                found = try_home(pkg / "libexec" / "openjdk.jdk" / "Contents" / "Home")
                if found:
                    return found

    java_on_path = shutil.which("java", path=env.get("PATH"))
    if java_on_path and _java_works(env):
        resolved_bin = Path(java_on_path).resolve().parent
        if resolved_bin.name == "bin" and (resolved_bin / "javac").is_file() and resolved_bin.parent != Path("/usr"):
            env["JAVA_HOME"] = str(resolved_bin.parent)
        return env

    raise RunnerError("missing_jdk", "No working JDK found via JAVA_HOME, macOS JVM paths, or PATH.")


def _terminate_process_group(proc: subprocess.Popen[str]) -> None:
    """Terminate a child process group cleanly, escalating to SIGKILL if needed."""
    if proc.poll() is not None:
        return
    try:
        pgid = os.getpgid(proc.pid)
        os.killpg(pgid, signal.SIGTERM)
    except OSError:
        proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            pgid = os.getpgid(proc.pid)
            os.killpg(pgid, signal.SIGKILL)
        except OSError:
            proc.kill()
        proc.wait(timeout=5)


def run_gradle_test(
    temp_exercise: Path,
    env: Dict[str, str],
    timeout_seconds: int,
    extra_gradle_args: Sequence[str] = (),
) -> Tuple[List[str], int, str, str]:
    """Execute `./gradlew test` inside `temp_exercise` with signal/timeout handling."""
    gradlew = temp_exercise / "gradlew"
    if not gradlew.is_file():
        raise RunnerError("missing_gradlew", f"Gradle wrapper not found at {gradlew}")

    gradlew.chmod(gradlew.stat().st_mode | 0o111)
    cmd = ["./gradlew", "--no-daemon", "test", *extra_gradle_args]

    proc = subprocess.Popen(
        cmd,
        cwd=str(temp_exercise),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )

    received_signal: Optional[int] = None
    prev_sigint = signal.getsignal(signal.SIGINT)
    prev_sigterm = signal.getsignal(signal.SIGTERM)

    def _signal_handler(signum: int, _frame: Any) -> None:
        nonlocal received_signal
        received_signal = signum
        _terminate_process_group(proc)
        raise KeyboardInterrupt(f"Interrupted by signal {signum}")

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    try:
        stdout, stderr = proc.communicate(timeout=timeout_seconds)
        return cmd, proc.returncode, stdout, stderr
    except subprocess.TimeoutExpired as exc:
        _terminate_process_group(proc)
        stdout = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout.decode("utf-8", errors="replace") if exc.stdout else "")
        stderr = exc.stderr if isinstance(exc.stderr, str) else (exc.stderr.decode("utf-8", errors="replace") if exc.stderr else "")
        raise RunnerError(
            "timeout",
            f"Gradle command timed out after {timeout_seconds}s: {' '.join(cmd)}\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}",
            exit_code=124,
        ) from exc
    except KeyboardInterrupt as exc:
        _terminate_process_group(proc)
        sig_exit = 128 + received_signal if received_signal else 130
        raise RunnerError(
            "interrupted",
            f"Runner interrupted by signal {received_signal or 'SIGINT'}; child terminated and temp dir cleaned.",
            exit_code=sig_exit,
        ) from exc
    finally:
        signal.signal(signal.SIGINT, prev_sigint)
        signal.signal(signal.SIGTERM, prev_sigterm)


def parse_junit_reports(results_dir: Path) -> JUnitSummary:
    """Parse JUnit XML reports in `results_dir` and return aggregated counts."""
    if not results_dir.is_dir():
        raise RunnerError("missing_reports", f"JUnit report directory does not exist: {results_dir}")

    xml_files = sorted(results_dir.glob("TEST-*.xml"))
    if not xml_files:
        raise RunnerError("missing_reports", f"No JUnit XML report files found in {results_dir}")

    total = 0
    failed = 0
    errors = 0
    skipped = 0
    seen_cases: set[Tuple[str, str]] = set()
    counted_cases = 0

    for xml_file in xml_files:
        try:
            root = ET.parse(xml_file).getroot()
        except ET.ParseError as exc:
            raise RunnerError("invalid_report", f"Failed to parse JUnit XML {xml_file}: {exc}") from exc

        suites = [root] if root.tag == "testsuite" else root.findall(".//testsuite")
        if not suites:
            raise RunnerError("invalid_report", f"No <testsuite> element found in {xml_file}")

        for suite in suites:
            testcases = suite.findall("testcase")
            suite_total = int(suite.attrib["tests"]) if "tests" in suite.attrib else len(testcases)
            suite_failed = int(suite.attrib.get("failures", 0))
            suite_errors = int(suite.attrib.get("errors", 0))
            suite_skipped = int(suite.attrib.get("skipped", 0))

            # Avoid double-counting if identical (classname, name) cases appear in multiple reports.
            unique_in_suite = 0
            for tc in testcases:
                key = (tc.attrib.get("classname", ""), tc.attrib.get("name", ""))
                if key != ("", "") and key in seen_cases:
                    continue
                if key != ("", ""):
                    seen_cases.add(key)
                unique_in_suite += 1

            if testcases and unique_in_suite == 0:
                continue

            total += suite_total
            failed += suite_failed
            errors += suite_errors
            skipped += suite_skipped
            counted_cases += unique_in_suite

    executed = max(0, total - skipped)
    passed = max(0, executed - failed - errors)

    return JUnitSummary(
        report_files=[f.name for f in xml_files],
        total=total,
        executed=executed,
        passed=passed,
        failed=failed,
        errors=errors,
        skipped=skipped,
    )


def run_isolated_reference_tests(
    exercise_dir: Path,
    reference_override: Optional[Path] = None,
    temp_parent: Optional[Path] = None,
    timeout_seconds: int = 120,
    extra_gradle_args: Sequence[str] = (),
) -> Dict[str, Any]:
    """Copy `exercise_dir` to a temp dir, substitute reference, run Gradle, and validate."""
    resolved_roles = load_and_validate_config(exercise_dir)
    solution_files = resolved_roles["solution"]
    example_files = resolved_roles["example"]

    if reference_override is not None:
        if not reference_override.is_file():
            raise RunnerError("missing_reference", f"Reference override does not exist: {reference_override}")
        source_refs = [reference_override.resolve()]
    else:
        source_refs = example_files

    if len(source_refs) != len(solution_files):
        raise RunnerError(
            "mapping_mismatch",
            f"Expected {len(solution_files)} reference file(s) to match solution files, got {len(source_refs)}",
        )

    java_env = detect_java_env()
    temp_dir_kwargs: Dict[str, Any] = {"prefix": "r58_t049_"}
    if temp_parent is not None:
        temp_parent.mkdir(parents=True, exist_ok=True)
        temp_dir_kwargs["dir"] = str(temp_parent)

    temp_root_path: Optional[Path] = None
    with tempfile.TemporaryDirectory(**temp_dir_kwargs) as tmp_dir:
        temp_root_path = Path(tmp_dir)
        temp_exercise = temp_root_path / exercise_dir.name
        shutil.copytree(
            exercise_dir,
            temp_exercise,
            symlinks=False,
            ignore=shutil.ignore_patterns("build", ".gradle"),
        )

        # Substitute maintained reference into the temporary exercise's solution path(s).
        for src_ref, orig_sol in zip(source_refs, solution_files):
            rel_sol = orig_sol.relative_to(exercise_dir.resolve())
            dest_sol = temp_exercise / rel_sol
            dest_sol.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_ref, dest_sol)

        cmd, returncode, stdout, stderr = run_gradle_test(
            temp_exercise=temp_exercise,
            env=java_env,
            timeout_seconds=timeout_seconds,
            extra_gradle_args=extra_gradle_args,
        )

        results_dir = temp_exercise / "build" / "test-results" / "test"
        summary: Optional[JUnitSummary] = None
        report_error: Optional[str] = None
        try:
            summary = parse_junit_reports(results_dir)
        except RunnerError as exc:
            report_error = str(exc)

        if returncode != 0:
            detail = (
                f"total={summary.total}, executed={summary.executed}, passed={summary.passed}, "
                f"failed={summary.failed}, errors={summary.errors}, skipped={summary.skipped}"
                if summary
                else (report_error or "no JUnit summary")
            )
            raise RunnerError(
                "gradle_failed",
                f"Gradle exited with code {returncode} ({detail}).\nCommand: {' '.join(cmd)}\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}",
            )

        if summary is None:
            raise RunnerError("missing_reports", report_error or "Missing JUnit XML reports")

        if summary.total == 0 or summary.executed == 0:
            raise RunnerError(
                "zero_tests",
                f"Zero tests executed (total={summary.total}, executed={summary.executed}, skipped={summary.skipped}).",
            )

        if summary.failed > 0 or summary.errors > 0:
            raise RunnerError(
                "test_failures",
                f"Tests failed: failed={summary.failed}, errors={summary.errors} (executed={summary.executed}).",
            )

        return {
            "status": "pass",
            "exercise_dir": str(exercise_dir),
            "temp_dir": str(temp_root_path),
            "command": cmd,
            "returncode": returncode,
            "summary": asdict(summary),
            "stdout": stdout,
            "stderr": stderr,
        }


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Isolated Hello World reference test runner (R58-T049).")
    parser.add_argument(
        "--exercise-dir",
        type=Path,
        default=None,
        help="Path to hello-world exercise directory (defaults to <repo_root>/exercises/practice/hello-world).",
    )
    parser.add_argument(
        "--reference-override",
        type=Path,
        default=None,
        help="Optional Java reference file to substitute in the temporary copy instead of files.example.",
    )
    parser.add_argument(
        "--temp-parent",
        type=Path,
        default=None,
        help="Optional parent directory for the disposable temporary directory.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="Timeout in seconds for `./gradlew test` (default: 120).",
    )
    parser.add_argument(
        "--gradle-arg",
        action="append",
        default=[],
        help="Extra argument to pass to `./gradlew test` (repeatable).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON result on success.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    try:
        repo_root = find_repo_root()
        exercise_dir = (args.exercise_dir or (repo_root / "exercises" / "practice" / "hello-world")).resolve()
        result = run_isolated_reference_tests(
            exercise_dir=exercise_dir,
            reference_override=args.reference_override,
            temp_parent=args.temp_parent,
            timeout_seconds=args.timeout,
            extra_gradle_args=args.gradle_arg,
        )
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            s = result["summary"]
            print(f"[PASS] Isolated reference test run succeeded for {exercise_dir.name}")
            print(f"Command: {' '.join(result['command'])} (rc={result['returncode']})")
            print(
                f"Tests: total={s['total']}, executed={s['executed']}, passed={s['passed']}, "
                f"failed={s['failed']}, errors={s['errors']}, skipped={s['skipped']}"
            )
            print(f"Reports: {', '.join(s['report_files'])}")
            print(f"Temp directory cleaned: {result['temp_dir']}")
        return 0
    except RunnerError as exc:
        print(f"[FAIL] category={exc.category}: {exc}", file=sys.stderr)
        return exc.exit_code


if __name__ == "__main__":
    sys.exit(main())
