#!/usr/bin/env python3
"""Automated verification for R58-T047 (Poker Java language hint)."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

EXPECTED_NORMAL_OUTPUT = "\n".join([
    "Initial bestHands: [4D 5S 6S 8D 3C]",
    "After set(0, ...): [3S 4S 5D 6H JH]",
    "After add(...): [3S 4S 5D 6H JH, 3H 4H 5C 6C JD]",
])

EXPECTED_PITFALL_OUTPUT = "\n".join([
    "Calling add() on Arrays.asList(...) threw: java.lang.UnsupportedOperationException",
    "Calling set() on Collections.singletonList(...) threw: java.lang.UnsupportedOperationException",
])


def _is_working_jdk_pair(javac_bin: Path, java_bin: Path) -> bool:
    """Verify javac and java are executable and report a compatible Java version."""
    if not (javac_bin.is_file() and java_bin.is_file()):
        return False
    jc_ver = subprocess.run([str(javac_bin), "-version"], capture_output=True, text=True, check=False)
    jv_ver = subprocess.run([str(java_bin), "-version"], capture_output=True, text=True, check=False)
    return jc_ver.returncode == 0 and jv_ver.returncode == 0


def find_jdk_bin() -> tuple[str, str]:
    """Locate working javac and java via JAVA_HOME, PATH, or standard OS discovery."""
    candidates: list[Path] = []
    if os.environ.get("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]) / "bin")

    path_javac = shutil.which("javac")
    path_java = shutil.which("java")
    if path_javac and path_java:
        # Check PATH binaries before resolving symlinks, and also check resolved bin dir
        candidates.append(Path(path_javac).parent)
        candidates.append(Path(path_javac).resolve().parent)

    if sys.platform == "darwin" and Path("/usr/libexec/java_home").is_file():
        jh_proc = subprocess.run(["/usr/libexec/java_home"], capture_output=True, text=True, check=False)
        if jh_proc.returncode == 0 and jh_proc.stdout.strip():
            candidates.append(Path(jh_proc.stdout.strip()) / "bin")

    for bin_dir in candidates:
        jc = bin_dir / "javac"
        jv = bin_dir / "java"
        if _is_working_jdk_pair(jc, jv):
            return str(jc), str(jv)

    raise RuntimeError(
        "Could not locate a working JDK (javac and java). "
        "Set JAVA_HOME or add a compatible JDK bin directory to PATH."
    )


def parse_junit_reports(report_dir: Path) -> dict[str, int]:
    """Parse JUnit XML reports in report_dir and return aggregated counts."""
    if not report_dir.is_dir():
        raise RuntimeError(f"JUnit report directory not found: {report_dir}")

    xml_files = sorted(report_dir.glob("TEST-*.xml"))
    if not xml_files:
        raise RuntimeError(f"No JUnit XML test reports found in {report_dir}")

    total = 0
    failures = 0
    errors = 0
    skipped = 0

    for xml_file in xml_files:
        try:
            tree = ET.parse(xml_file)
        except ET.ParseError as exc:
            raise RuntimeError(f"Malformed JUnit XML report {xml_file}: {exc}") from exc

        root = tree.getroot()
        suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
        if not suites:
            raise RuntimeError(f"No testsuite element found in {xml_file}")

        for suite in suites:
            try:
                total += int(suite.attrib["tests"])
                failures += int(suite.attrib.get("failures", "0"))
                errors += int(suite.attrib.get("errors", "0"))
                skipped += int(suite.attrib.get("skipped", "0"))
            except (KeyError, ValueError) as exc:
                raise RuntimeError(f"Invalid testsuite attributes in {xml_file}: {exc}") from exc

    executed = total - skipped
    passed = executed - failures - errors
    return {
        "total": total,
        "executed": executed,
        "passed": passed,
        "failures": failures,
        "errors": errors,
        "skipped": skipped,
    }


def verify_reference_exercise(
    exercise_dir: Path,
    java_home: Path | None,
    enable_all_in_temp: bool = False,
) -> tuple[dict[str, int], int, str, str, str]:
    """Copy exercise to temp dir, substitute reference Poker.java, run ./gradlew test, and parse XML."""
    config_path = exercise_dir / ".meta" / "config.json"
    if not config_path.is_file():
        raise RuntimeError(f"Missing config.json: {config_path}")

    config = json.loads(config_path.read_text(encoding="utf-8"))
    files = config.get("files", {})
    solution_rel = files["solution"][0]
    test_rel = files["test"][0]
    example_rel = files["example"][0]

    with tempfile.TemporaryDirectory(prefix="poker-ref-check-") as tmp:
        tmp_exercise = Path(tmp) / "poker"
        shutil.copytree(exercise_dir, tmp_exercise, symlinks=True)

        ref_file = tmp_exercise / example_rel
        sol_file = tmp_exercise / solution_rel
        test_file = tmp_exercise / test_rel

        if not ref_file.is_file():
            raise RuntimeError(f"Reference file missing: {ref_file}")
        if not test_file.is_file():
            raise RuntimeError(f"Test file missing: {test_file}")

        sol_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ref_file, sol_file)

        if enable_all_in_temp:
            filtered_lines = [
                line
                for line in test_file.read_text(encoding="utf-8").splitlines(keepends=True)
                if "@Disabled" not in line
            ]
            test_file.write_text("".join(filtered_lines), encoding="utf-8")

        gradlew = tmp_exercise / "gradlew"
        if not gradlew.is_file():
            raise RuntimeError(f"Gradle wrapper missing: {gradlew}")
        gradlew.chmod(gradlew.stat().st_mode | 0o111)

        env = os.environ.copy()
        if java_home is not None:
            env["JAVA_HOME"] = str(java_home)
            env["PATH"] = f"{java_home / 'bin'}{os.pathsep}{env.get('PATH', '')}"

        proc = subprocess.run(
            ["./gradlew", "test"],
            cwd=tmp_exercise,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        # Capture Gradle version from the same environment
        ver_proc = subprocess.run(
            ["./gradlew", "--version"],
            cwd=tmp_exercise,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        if proc.returncode != 0:
            raise RuntimeError(
                f"Gradle test failed with return code {proc.returncode}.\n"
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )

        report_dir = tmp_exercise / "build" / "test-results" / "test"
        counts = parse_junit_reports(report_dir)

        if counts["executed"] <= 0:
            raise RuntimeError(f"Zero tests executed (counts={counts}).")
        if counts["failures"] > 0 or counts["errors"] > 0:
            raise RuntimeError(f"Reference tests had failures/errors: {counts}")

        return counts, proc.returncode, proc.stdout, proc.stderr, ver_proc.stdout


def verify_micro_example(
    example_java: Path,
    hints_md: Path,
    javac_bin: str,
    java_bin: str,
) -> tuple[str, str, list[str]]:
    """Compile and run PokerLanguageExample.java, asserting outputs match expected and hints.md."""
    if not example_java.is_file():
        raise RuntimeError(f"Micro-example source not found: {example_java}")
    if not hints_md.is_file():
        raise RuntimeError(f"hints.md not found: {hints_md}")

    with tempfile.TemporaryDirectory(prefix="poker-micro-example-") as tmp:
        classes_dir = Path(tmp) / "classes"
        classes_dir.mkdir(parents=True, exist_ok=True)

        compile_proc = subprocess.run(
            [javac_bin, "-d", str(classes_dir), str(example_java)],
            capture_output=True,
            text=True,
            check=False,
        )
        if compile_proc.returncode != 0:
            raise RuntimeError(
                f"Micro-example compilation failed (rc={compile_proc.returncode}):\n"
                f"{compile_proc.stdout}\n{compile_proc.stderr}"
            )

        normal_proc = subprocess.run(
            [java_bin, "-cp", str(classes_dir), "PokerLanguageExample", "normal"],
            capture_output=True,
            text=True,
            check=False,
        )
        if normal_proc.returncode != 0:
            raise RuntimeError(
                f"Micro-example normal run failed (rc={normal_proc.returncode}):\n"
                f"{normal_proc.stdout}\n{normal_proc.stderr}"
            )

        pitfall_proc = subprocess.run(
            [java_bin, "-cp", str(classes_dir), "PokerLanguageExample", "pitfall"],
            capture_output=True,
            text=True,
            check=False,
        )
        if pitfall_proc.returncode != 0:
            raise RuntimeError(
                f"Micro-example pitfall run failed (rc={pitfall_proc.returncode}):\n"
                f"{pitfall_proc.stdout}\n{pitfall_proc.stderr}"
            )

        actual_normal = normal_proc.stdout.strip()
        actual_pitfall = pitfall_proc.stdout.strip()

        assertions: list[str] = []
        if actual_normal != EXPECTED_NORMAL_OUTPUT:
            raise AssertionError(
                f"Normal output mismatch!\nExpected:\n{EXPECTED_NORMAL_OUTPUT}\nActual:\n{actual_normal}"
            )
        assertions.append("PASS: normal micro-example output matches expected output")

        if actual_pitfall != EXPECTED_PITFALL_OUTPUT:
            raise AssertionError(
                f"Pitfall output mismatch!\nExpected:\n{EXPECTED_PITFALL_OUTPUT}\nActual:\n{actual_pitfall}"
            )
        assertions.append("PASS: pitfall micro-example output matches expected output")

        hints_text = hints_md.read_text(encoding="utf-8")
        if EXPECTED_NORMAL_OUTPUT not in hints_text:
            raise AssertionError("Expected normal output not found verbatim in hints.md")
        assertions.append("PASS: hints.md contains exact normal micro-example output")

        if EXPECTED_PITFALL_OUTPUT not in hints_text:
            raise AssertionError("Expected pitfall output not found verbatim in hints.md")
        assertions.append("PASS: hints.md contains exact pitfall micro-example output")

        return actual_normal, actual_pitfall, assertions


def write_evidence(
    evidence_dir: Path,
    counts: dict[str, int],
    full_counts: dict[str, int],
    gradle_rc: int,
    full_gradle_rc: int,
    gradle_stdout: str,
    gradle_stderr: str,
    gradle_version_out: str,
    actual_normal: str,
    actual_pitfall: str,
    assertions: list[str],
    java_bin: str,
) -> None:
    """Persist reproducible execution evidence under work/R58-T047/evidence/."""
    evidence_dir.mkdir(parents=True, exist_ok=True)

    java_ver_proc = subprocess.run(
        [java_bin, "-version"],
        capture_output=True,
        text=True,
        check=False,
    )
    java_ver_text = (java_ver_proc.stderr or java_ver_proc.stdout).strip()

    (evidence_dir / "tool-versions.txt").write_text(
        "\n".join([
            f"Python: {sys.version.splitlines()[0]} ({platform.platform()})",
            "",
            "Java:",
            java_ver_text,
            "",
            "Gradle:",
            gradle_version_out.strip(),
            "",
        ]),
        encoding="utf-8",
    )

    (evidence_dir / "test-inputs.txt").write_text(
        "\n".join([
            "1. Reference verification:",
            "   Exercise: exercises/practice/poker",
            "   Config: exercises/practice/poker/.meta/config.json",
            "   Substituted reference: .meta/src/reference/java/Poker.java -> src/main/java/Poker.java (in temp copy)",
            "   Command: ./gradlew test",
            "",
            "2. Micro-example verification:",
            "   Source: work/R58-T047/PokerLanguageExample.java",
            "   Modes executed: normal, pitfall",
            "",
        ]),
        encoding="utf-8",
    )

    (evidence_dir / "expected-results.txt").write_text(
        "\n".join([
            "[Normal Case Expected Output]",
            EXPECTED_NORMAL_OUTPUT,
            "",
            "[Contrasting Pitfall Expected Output]",
            EXPECTED_PITFALL_OUTPUT,
            "",
        ]),
        encoding="utf-8",
    )

    (evidence_dir / "actual-results.txt").write_text(
        "\n".join([
            "[Normal Case Actual Output]",
            actual_normal,
            "",
            "[Contrasting Pitfall Actual Output]",
            actual_pitfall,
            "",
        ]),
        encoding="utf-8",
    )

    (evidence_dir / "micro-example-output.txt").write_text(
        "\n".join([
            "[Normal Case]",
            actual_normal,
            "",
            "[Contrasting Pitfall]",
            actual_pitfall,
            "",
            "[Assertions]",
            *assertions,
            "",
        ]),
        encoding="utf-8",
    )

    (evidence_dir / "reference-test-output.txt").write_text(
        "\n".join([
            f"Return code: {gradle_rc}",
            "",
            "=== STDOUT ===",
            gradle_stdout.strip(),
            "",
            "=== STDERR ===",
            gradle_stderr.strip(),
            "",
        ]),
        encoding="utf-8",
    )

    (evidence_dir / "test-summary.txt").write_text(
        "\n".join([
            "[1] Normal Enabled Test Suite (unmodified PokerTest.java):",
            f"Gradle return code: {gradle_rc}",
            f"Total tests in suite: {counts['total']}",
            f"Executed tests: {counts['executed']}",
            f"Passed tests: {counts['passed']}",
            f"Failed tests: {counts['failures']}",
            f"Errored tests: {counts['errors']}",
            f"Skipped tests (@Disabled in PokerTest.java): {counts['skipped']}",
            "",
            "[2] Additional Isolated Full-Suite Check (temp copy with @Disabled removed):",
            f"Gradle return code: {full_gradle_rc}",
            f"Total tests in suite: {full_counts['total']}",
            f"Executed tests: {full_counts['executed']}",
            f"Passed tests: {full_counts['passed']}",
            f"Failed tests: {full_counts['failures']}",
            f"Errored tests: {full_counts['errors']}",
            f"Skipped tests: {full_counts['skipped']}",
            "",
            "Micro-example assertions:",
            *assertions,
            "",
        ]),
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Poker reference tests and Java micro-example.")
    parser.add_argument(
        "--exercise-dir",
        type=Path,
        default=Path("exercises/practice/poker"),
        help="Path to the Poker exercise directory.",
    )
    parser.add_argument(
        "--skip-evidence",
        action="store_true",
        help="Do not overwrite work/R58-T047/evidence/.",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    exercise_dir = args.exercise_dir if args.exercise_dir.is_absolute() else repo_root / args.exercise_dir
    task_dir = repo_root / "work" / "R58-T047"
    example_java = task_dir / "PokerLanguageExample.java"
    hints_md = exercise_dir / ".docs" / "hints.md"
    evidence_dir = task_dir / "evidence"

    javac_bin, java_bin = find_jdk_bin()
    java_home = Path(java_bin).resolve().parent.parent

    counts, gradle_rc, gradle_stdout, gradle_stderr, gradle_ver = verify_reference_exercise(
        exercise_dir, java_home, enable_all_in_temp=False
    )
    full_counts, full_gradle_rc, _, _, _ = verify_reference_exercise(
        exercise_dir, java_home, enable_all_in_temp=True
    )
    actual_normal, actual_pitfall, assertions = verify_micro_example(
        example_java, hints_md, javac_bin, java_bin
    )

    if not args.skip_evidence:
        write_evidence(
            evidence_dir,
            counts,
            full_counts,
            gradle_rc,
            full_gradle_rc,
            gradle_stdout,
            gradle_stderr,
            gradle_ver,
            actual_normal,
            actual_pitfall,
            assertions,
            java_bin,
        )

    print("=== R58-T047 Verification Summary ===")
    print(f"Normal enabled test suite (unmodified PokerTest.java) - Gradle rc: {gradle_rc}")
    print(
        f"  Executed: {counts['executed']}, Passed: {counts['passed']}, "
        f"Failed: {counts['failures']}, Errors: {counts['errors']}, "
        f"Skipped: {counts['skipped']} (Total in suite: {counts['total']})"
    )
    print(f"Isolated full-suite check (temp copy, @Disabled removed) - Gradle rc: {full_gradle_rc}")
    print(
        f"  Executed: {full_counts['executed']}, Passed: {full_counts['passed']}, "
        f"Failed: {full_counts['failures']}, Errors: {full_counts['errors']}, "
        f"Skipped: {full_counts['skipped']} (Total in suite: {full_counts['total']})"
    )
    print("\nMicro-example expected output (normal):")
    print(EXPECTED_NORMAL_OUTPUT)
    print("\nMicro-example actual output (normal):")
    print(actual_normal)
    print("\nMicro-example expected output (pitfall):")
    print(EXPECTED_PITFALL_OUTPUT)
    print("\nMicro-example actual output (pitfall):")
    print(actual_pitfall)
    print("\nMicro-example assertion results:")
    for line in assertions:
        print(f"  - {line}")

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
