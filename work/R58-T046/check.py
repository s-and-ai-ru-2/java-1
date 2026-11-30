#!/usr/bin/env python3
"""Automated checker comparing the reference Camicia implementation against the alternative."""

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
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TestCaseResult:
    classname: str
    name: str
    status: str  # "passed", "failed", "error", "skipped"
    time_sec: float


@dataclass(frozen=True)
class SuiteRunResult:
    label: str
    exit_code: int
    stdout: str
    stderr: str
    total: int
    executed: int
    passed: int
    failures: int
    errors: int
    skipped: int
    cases: list[TestCaseResult]


def find_repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def load_exercise_config(exercise_dir: Path) -> dict:
    config_path = exercise_dir / ".meta" / "config.json"
    if not config_path.is_file():
        raise FileNotFoundError(f"Missing exercise config: {config_path}")
    with config_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def extract_enabled_test_names(test_file: Path, include_disabled: bool = False) -> set[str]:
    """Parse JUnit 5 @Test display names (or method names) for enabled tests."""
    text = test_file.read_text(encoding="utf-8")
    lines = text.splitlines()
    enabled: set[str] = set()
    has_disabled = False
    has_test = False
    display_name: str | None = None
    display_re = re.compile(r'@DisplayName\("([^"]+)"\)')
    method_re = re.compile(r"\bpublic\s+void\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("@Disabled"):
            has_disabled = True
        elif stripped.startswith("@Test"):
            has_test = True
        elif stripped.startswith("@DisplayName"):
            m_disp = display_re.search(stripped)
            if m_disp:
                display_name = m_disp.group(1)
        elif stripped.startswith("@"):
            continue
        else:
            match = method_re.search(stripped)
            if match:
                if has_test and (include_disabled or not has_disabled):
                    enabled.add(display_name if display_name is not None else match.group(1))
                has_disabled = False
                has_test = False
                display_name = None
    return enabled


def strip_disabled_annotations(test_file: Path) -> None:
    lines = test_file.read_text(encoding="utf-8").splitlines(keepends=True)
    filtered = [line for line in lines if "@Disabled" not in line]
    test_file.write_text("".join(filtered), encoding="utf-8")


def parse_junit_xml(report_dir: Path) -> tuple[int, int, int, int, list[TestCaseResult]]:
    if not report_dir.is_dir():
        raise FileNotFoundError(f"JUnit XML report directory not found: {report_dir}")

    xml_files = sorted(report_dir.glob("TEST-*.xml"))
    if not xml_files:
        raise FileNotFoundError(f"No TEST-*.xml reports found in: {report_dir}")

    total = 0
    failures = 0
    errors = 0
    skipped = 0
    cases: list[TestCaseResult] = []

    for xml_file in xml_files:
        try:
            tree = ET.parse(xml_file)
        except ET.ParseError as exc:
            raise ValueError(f"Malformed JUnit XML report {xml_file}: {exc}") from exc

        root = tree.getroot()
        if root.tag != "testsuite":
            raise ValueError(f"Unexpected root element '{root.tag}' in {xml_file}")

        try:
            total += int(root.attrib["tests"])
            failures += int(root.attrib["failures"])
            errors += int(root.attrib["errors"])
            skipped += int(root.attrib["skipped"])
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Missing or invalid summary attributes in {xml_file}: {exc}") from exc

        for tc in root.findall("testcase"):
            classname = tc.attrib.get("classname", "")
            name = tc.attrib.get("name", "")
            time_val = float(tc.attrib.get("time", "0") or 0.0)
            if tc.find("failure") is not None:
                status = "failed"
            elif tc.find("error") is not None:
                status = "error"
            elif tc.find("skipped") is not None:
                status = "skipped"
            else:
                status = "passed"
            cases.append(TestCaseResult(classname=classname, name=name, status=status, time_sec=time_val))

    return total, failures, errors, skipped, cases


def run_implementation(
    label: str,
    exercise_dir: Path,
    config: dict,
    override_camicia: Path | None,
    include_disabled: bool,
) -> SuiteRunResult:
    solution_files = [Path(p) for p in config["files"]["solution"]]
    example_files = [Path(p) for p in config["files"]["example"]]
    test_files = [Path(p) for p in config["files"]["test"]]

    with tempfile.TemporaryDirectory(prefix=f"camicia-{label}-") as tmp:
        scratch = Path(tmp) / "camicia"
        # Copy entire exercise including hidden files (.meta, .docs) and Gradle wrapper.
        shutil.copytree(exercise_dir, scratch, symlinks=True)

        # Map reference/example files into scratch src/main/java matching solution paths.
        solution_by_name = {p.name: p for p in solution_files}
        for example_rel in example_files:
            src = scratch / example_rel
            if not src.is_file():
                raise FileNotFoundError(f"Missing reference file in scratch: {src}")
            target_rel = solution_by_name.get(example_rel.name, Path("src/main/java") / example_rel.name)
            dst = scratch / target_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        if override_camicia is not None:
            if not override_camicia.is_file():
                raise FileNotFoundError(f"Alternative implementation not found: {override_camicia}")
            target_rel = solution_by_name.get("Camicia.java", Path("src/main/java/Camicia.java"))
            shutil.copy2(override_camicia, scratch / target_rel)

        if include_disabled:
            for test_rel in test_files:
                strip_disabled_annotations(scratch / test_rel)

        gradlew = scratch / ("gradlew.bat" if os.name == "nt" else "gradlew")
        if os.name != "nt":
            gradlew.chmod(gradlew.stat().st_mode | 0o111)

        proc = subprocess.run(
            [str(gradlew), "test", "--no-daemon"],
            cwd=scratch,
            capture_output=True,
            text=True,
            check=False,
        )

        report_dir = scratch / "build" / "test-results" / "test"
        total, failures, errors, skipped, cases = parse_junit_xml(report_dir)
        executed = total - skipped
        passed = total - failures - errors - skipped

        return SuiteRunResult(
            label=label,
            exit_code=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            total=total,
            executed=executed,
            passed=passed,
            failures=failures,
            errors=errors,
            skipped=skipped,
            cases=cases,
        )


def validate_result(result: SuiteRunResult, required_methods: set[str]) -> list[str]:
    problems: list[str] = []
    if result.exit_code != 0:
        problems.append(f"[{result.label}] Gradle exited with non-zero code {result.exit_code}")
    if result.executed <= 0:
        problems.append(f"[{result.label}] Zero tests executed (total={result.total}, skipped={result.skipped})")
    if result.failures > 0 or result.errors > 0:
        problems.append(
            f"[{result.label}] Test failures/errors detected (failures={result.failures}, errors={result.errors})"
        )

    case_by_method = {c.name.removesuffix("()"): c for c in result.cases}
    for req in sorted(required_methods):
        tc = case_by_method.get(req)
        if tc is None:
            problems.append(f"[{result.label}] Required test missing from report: {req}")
        elif tc.status != "passed":
            problems.append(f"[{result.label}] Required test '{req}' did not pass (status={tc.status})")

    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify reference and alternative Camicia implementations.")
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Strip @Disabled in scratch copies to execute all 28 test cases.",
    )
    parser.add_argument(
        "--alternative",
        type=Path,
        default=Path(__file__).resolve().parent / "Camicia.java",
        help="Path to the alternative Camicia.java implementation.",
    )
    parser.add_argument(
        "--write-evidence",
        type=Path,
        default=None,
        help="Optional directory to save captured outputs and comparison JSON.",
    )
    args = parser.parse_args()

    repo_root = find_repo_root()
    exercise_dir = repo_root / "exercises" / "practice" / "camicia"
    config = load_exercise_config(exercise_dir)

    test_files = [exercise_dir / Path(p) for p in config["files"]["test"]]
    required_methods: set[str] = set()
    for tf in test_files:
        required_methods.update(extract_enabled_test_names(tf, include_disabled=args.include_disabled))

    if not required_methods:
        print("ERROR: No enabled test methods found in test suite.", file=sys.stderr)
        return 1

    try:
        ref_res = run_implementation(
            label="reference",
            exercise_dir=exercise_dir,
            config=config,
            override_camicia=None,
            include_disabled=args.include_disabled,
        )
        alt_res = run_implementation(
            label="alternative",
            exercise_dir=exercise_dir,
            config=config,
            override_camicia=args.alternative,
            include_disabled=args.include_disabled,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    problems: list[str] = []
    problems.extend(validate_result(ref_res, required_methods))
    problems.extend(validate_result(alt_res, required_methods))

    ref_passed = {c.name for c in ref_res.cases if c.status == "passed"}
    alt_passed = {c.name for c in alt_res.cases if c.status == "passed"}
    if ref_passed != alt_passed:
        problems.append(
            f"Passed test sets differ: ref_only={sorted(ref_passed - alt_passed)}, "
            f"alt_only={sorted(alt_passed - ref_passed)}"
        )

    if ref_res.executed != alt_res.executed or ref_res.total != alt_res.total:
        problems.append(
            f"Test count mismatch: reference=(total={ref_res.total}, executed={ref_res.executed}) "
            f"vs alternative=(total={alt_res.total}, executed={alt_res.executed})"
        )

    print("=== Camicia Implementation Comparison ===")
    print(f"Mode: {'all tests (@Disabled stripped in scratch)' if args.include_disabled else 'enabled tests only'}")
    print(f"Required enabled tests: {sorted(required_methods)}")
    for res in (ref_res, alt_res):
        print(
            f"- {res.label}: exit={res.exit_code}, total={res.total}, executed={res.executed}, "
            f"passed={res.passed}, failures={res.failures}, errors={res.errors}, skipped={res.skipped}"
        )

    if args.write_evidence is not None:
        ev_dir = args.write_evidence
        ev_dir.mkdir(parents=True, exist_ok=True)
        suffix = "all" if args.include_disabled else "enabled"
        (ev_dir / f"reference_{suffix}.stdout.txt").write_text(ref_res.stdout, encoding="utf-8")
        (ev_dir / f"reference_{suffix}.stderr.txt").write_text(ref_res.stderr, encoding="utf-8")
        (ev_dir / f"alternative_{suffix}.stdout.txt").write_text(alt_res.stdout, encoding="utf-8")
        (ev_dir / f"alternative_{suffix}.stderr.txt").write_text(alt_res.stderr, encoding="utf-8")
        summary = {
            "mode": suffix,
            "required_tests": sorted(required_methods),
            "reference": {
                "exit_code": ref_res.exit_code,
                "total": ref_res.total,
                "executed": ref_res.executed,
                "passed": ref_res.passed,
                "failures": ref_res.failures,
                "errors": ref_res.errors,
                "skipped": ref_res.skipped,
                "cases": [c.__dict__ for c in ref_res.cases],
            },
            "alternative": {
                "exit_code": alt_res.exit_code,
                "total": alt_res.total,
                "executed": alt_res.executed,
                "passed": alt_res.passed,
                "failures": alt_res.failures,
                "errors": alt_res.errors,
                "skipped": alt_res.skipped,
                "cases": [c.__dict__ for c in alt_res.cases],
            },
        }
        (ev_dir / f"comparison_{suffix}.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )

    if problems:
        print("\nFAILED:", file=sys.stderr)
        for p in problems:
            print(f"  * {p}", file=sys.stderr)
        return 1

    print("\nSUCCESS: Both implementations passed the exact same enabled test suite.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
