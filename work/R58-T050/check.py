#!/usr/bin/env python3
"""Automated verification for R58-T050 (Grade School contract examples)."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SelectedCase:
    method_name: str
    display_name: str
    uuid: str
    required_source_snippets: tuple[str, ...]
    expected_summary: str
    required_hint_terms: tuple[str, ...]


SELECTED_CASES: tuple[SelectedCase, ...] = (
    SelectedCase(
        method_name="cannotAddSameStudentToMultipleGradesInTheRoster",
        display_name="Cannot add same student to multiple grades in the roster",
        uuid="7df542f1-57ce-433c-b249-ff77028ec479",
        required_source_snippets=(
            'assertThat(school.add("Blair", 2)).isTrue();',
            'assertThat(school.add("James", 2)).isTrue();',
            'assertThat(school.add("James", 3)).isFalse();',
            'assertThat(school.add("Paul", 3)).isTrue();',
        ),
        expected_summary='add("Blair", 2)->true; add("James", 2)->true; add("James", 3)->false; add("Paul", 3)->true',
        required_hint_terms=(
            "cannotAddSameStudentToMultipleGradesInTheRoster",
            "Cannot add same student to multiple grades in the roster",
            '"Blair", 2',
            '"James", 2',
            '"James", 3',
            '"Paul", 3',
            "`false`",
            "boolean",
            "Contract boundary",
        ),
    ),
    SelectedCase(
        method_name="studentsAreSortedByGradeAndThenByNameInTheRoster",
        display_name="Students are sorted by grades and then by name in the roster",
        uuid="180a8ff9-5b94-43fc-9db1-d46b4a8c93b6",
        required_source_snippets=(
            'school.add("Peter", 2);',
            'school.add("Anna", 1);',
            'school.add("Barb", 1);',
            'school.add("Zoe", 2);',
            'school.add("Alex", 2);',
            'school.add("Jim", 3);',
            'school.add("Charlie", 1);',
            'assertThat(school.roster()).containsExactly("Anna", "Barb", "Charlie", "Alex", "Peter", "Zoe", "Jim");',
        ),
        expected_summary='roster() -> ["Anna", "Barb", "Charlie", "Alex", "Peter", "Zoe", "Jim"]',
        required_hint_terms=(
            "studentsAreSortedByGradeAndThenByNameInTheRoster",
            "Students are sorted by grades and then by name in the roster",
            '"Peter", 2',
            '"Anna", 1',
            '"Charlie", 1',
            '["Anna", "Barb", "Charlie", "Alex", "Peter", "Zoe", "Jim"]',
            "List<String>",
            "Contract boundary",
        ),
    ),
    SelectedCase(
        method_name="gradeIsEmptyIfNoStudentsInThatGrade",
        display_name="Grade is empty if no students in that grade",
        uuid="1e0cf06b-26e0-4526-af2d-a2e2df6a51d6",
        required_source_snippets=(
            'school.add("Peter", 2);',
            'school.add("Zoe", 2);',
            'school.add("Alex", 2);',
            'school.add("Jim", 3);',
            "assertThat(school.grade(1)).isEmpty();",
        ),
        expected_summary="grade(1) -> [] (empty list)",
        required_hint_terms=(
            "gradeIsEmptyIfNoStudentsInThatGrade",
            "Grade is empty if no students in that grade",
            '"Jim", 3',
            "school.grade(1)",
            "empty list",
            "null",
            "Contract boundary",
        ),
    ),
)


def find_repo_root() -> Path:
    cur = Path(__file__).resolve()
    for parent in cur.parents:
        if (parent / ".git").exists() and (parent / "exercises" / "practice" / "grade-school").is_dir():
            return parent
    raise RuntimeError("Could not locate repository root containing exercises/practice/grade-school")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_env() -> dict[str, str]:
    env = os.environ.copy()
    if not env.get("JAVA_HOME"):
        candidate = Path("/Library/Java/JavaVirtualMachines/temurin-21.jdk/Contents/Home")
        if candidate.is_dir():
            env["JAVA_HOME"] = str(candidate)
            env["PATH"] = f"{candidate / 'bin'}:{env.get('PATH', '')}"
    return env


def parse_junit_xml(xml_path: Path) -> dict[str, object]:
    if not xml_path.is_file():
        raise AssertionError(f"Missing JUnit XML report: {xml_path}")
    tree = ET.parse(xml_path)
    root = tree.getroot()
    total = int(root.attrib["tests"])
    failures = int(root.attrib["failures"])
    errors = int(root.attrib["errors"])
    skipped = int(root.attrib["skipped"])
    executed = total - skipped
    passed = executed - failures - errors

    cases: dict[str, str] = {}
    for tc in root.findall("testcase"):
        name = tc.attrib["name"]
        if tc.find("skipped") is not None:
            status = "SKIPPED"
        elif tc.find("failure") is not None:
            status = "FAILED"
        elif tc.find("error") is not None:
            status = "ERROR"
        else:
            status = "PASSED"
        cases[name] = status

    return {
        "total": total,
        "executed": executed,
        "passed": passed,
        "failures": failures,
        "errors": errors,
        "skipped": skipped,
        "cases": cases,
    }


def enable_selected_cases_in_temp_test(test_file: Path, selected: tuple[SelectedCase, ...]) -> None:
    text = test_file.read_text(encoding="utf-8")
    for case in selected:
        pattern = re.compile(
            r'([ \t]*)@Disabled\("Remove to run test"\)\n'
            r'(\1@Test\n'
            r'\1@DisplayName\("' + re.escape(case.display_name) + r'"\)\n'
            r'\1public void ' + re.escape(case.method_name) + r'\()'
        )
        new_text, count = pattern.subn(r"\2", text, count=1)
        if count != 1:
            raise AssertionError(
                f"Expected 1 @Disabled annotation for {case.method_name} in temp test copy, found {count}"
            )
        text = new_text
    test_file.write_text(text, encoding="utf-8")


def run_gradle_in_temp(
    exercise_dir: Path,
    solution_rel: str,
    test_rel: str,
    example_rel: str,
    env: dict[str, str],
    enable_selected: bool,
) -> tuple[subprocess.CompletedProcess[str], dict[str, object]]:
    with tempfile.TemporaryDirectory(prefix="r58_t050_") as tmp:
        temp_ex = Path(tmp) / "grade-school"
        shutil.copytree(exercise_dir, temp_ex, ignore=shutil.ignore_patterns("build", ".gradle"))

        src_example = temp_ex / example_rel
        dst_solution = temp_ex / solution_rel
        if not src_example.is_file():
            raise AssertionError(f"Reference file not found in temp copy: {src_example}")
        dst_solution.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_example, dst_solution)

        if enable_selected:
            enable_selected_cases_in_temp_test(temp_ex / test_rel, SELECTED_CASES)

        proc = subprocess.run(
            ["./gradlew", "test", "--no-daemon"],
            cwd=temp_ex,
            env=env,
            capture_output=True,
            text=True,
        )
        xml_path = temp_ex / "build" / "test-results" / "test" / "TEST-SchoolTest.xml"
        summary = parse_junit_xml(xml_path)
        return proc, summary


def collect_tool_versions(exercise_dir: Path, env: dict[str, str]) -> str:
    lines = [
        f"OS: {platform.platform()}",
        f"Python: {sys.version.splitlines()[0]}",
        f"JAVA_HOME: {env.get('JAVA_HOME', '<unset>')}",
    ]
    for label, cmd, cwd in (
        ("java -version", ["java", "-version"], exercise_dir),
        ("javac -version", ["javac", "-version"], exercise_dir),
        ("./gradlew --version", ["./gradlew", "--version"], exercise_dir),
    ):
        res = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
        output = (res.stdout + res.stderr).strip()
        lines.append(f"\n{label} (rc={res.returncode}):\n{output}")
        if res.returncode != 0:
            raise AssertionError(f"Tool version check failed for {label}: {output}")
    return "\n".join(lines) + "\n"


def main() -> int:
    repo_root = find_repo_root()
    exercise_dir = repo_root / "exercises" / "practice" / "grade-school"
    work_dir = repo_root / "work" / "R58-T050"
    work_dir.mkdir(parents=True, exist_ok=True)

    config_path = exercise_dir / ".meta" / "config.json"
    tests_toml_path = exercise_dir / ".meta" / "tests.toml"
    hints_path = exercise_dir / ".docs" / "hints.md"
    instructions_path = exercise_dir / ".docs" / "instructions.md"
    decision_table_path = work_dir / "decision-table.md"

    for p in (config_path, tests_toml_path, hints_path, instructions_path, decision_table_path):
        if not p.is_file():
            raise AssertionError(f"Required file missing: {p}")

    config = json.loads(config_path.read_text(encoding="utf-8"))
    solution_rel = config["files"]["solution"][0]
    test_rel = config["files"]["test"][0]
    example_rel = config["files"]["example"][0]

    solution_path = exercise_dir / solution_rel
    test_path = exercise_dir / test_rel
    example_path = exercise_dir / example_rel

    protected_files = {
        "solution": solution_path,
        "test": test_path,
        "tests_toml": tests_toml_path,
        "reference": example_path,
        "config": config_path,
    }
    for name, p in protected_files.items():
        if not p.is_file():
            raise AssertionError(f"Protected file missing ({name}): {p}")

    hashes_before = {name: sha256_file(p) for name, p in protected_files.items()}
    env = build_env()

    # 1. Verify selected cases in SchoolTest.java, .meta/tests.toml, and decision-table.md
    test_src = test_path.read_text(encoding="utf-8")
    toml_src = tests_toml_path.read_text(encoding="utf-8")
    decision_src = decision_table_path.read_text(encoding="utf-8")

    selected_lines = [
        "Selected Cases for R58-T050 (Grade School)",
        "Note: Issue #35 and prompt contained malformed placeholders ') @Test @DisplayName(; ) @Test @DisplayName(; ) @Test @DisplayName('.",
        "These three actual subtle contract cases were selected from SchoolTest.java and .meta/tests.toml:",
        "",
    ]
    input_lines = ["Selected Case Inputs and Operations (from SchoolTest.java):", ""]
    for idx, case in enumerate(SELECTED_CASES, start=1):
        assert f'@DisplayName("{case.display_name}")' in test_src, f"Missing @DisplayName for {case.method_name}"
        assert f"public void {case.method_name}()" in test_src, f"Missing method {case.method_name}"
        assert f"[{case.uuid}]" in toml_src, f"Missing UUID {case.uuid} in .meta/tests.toml"
        assert f'description = "{case.display_name}"' in toml_src, f"Missing description for {case.uuid} in .meta/tests.toml"
        assert case.method_name in decision_src, f"Missing {case.method_name} in decision-table.md"
        assert case.uuid in decision_src, f"Missing {case.uuid} in decision-table.md"
        for snippet in case.required_source_snippets:
            assert snippet in test_src, f"Missing expected source snippet in SchoolTest.java: {snippet}"

        selected_lines.append(f"{idx}. {case.method_name} | @DisplayName(\"{case.display_name}\") | UUID: {case.uuid}")
        input_lines.append(f"[{idx}] {case.method_name}")
        for snippet in case.required_source_snippets:
            input_lines.append(f"  {snippet}")
        input_lines.append("")

    # 2. Verify hints.md accuracy
    hints_src = hints_path.read_text(encoding="utf-8")
    hints_checks: list[str] = []
    for case in SELECTED_CASES:
        for term in case.required_hint_terms:
            if term not in hints_src:
                raise AssertionError(f"hints.md missing required term '{term}' for {case.method_name}")
            hints_checks.append(f"PASS: hints.md contains '{term}' ({case.method_name})")
    for boundary_phrase in ("Do not infer extra validation", "unspecified", "Contract boundary"):
        if boundary_phrase.lower() not in hints_src.lower():
            raise AssertionError(f"hints.md missing contract boundary phrase: {boundary_phrase}")
        hints_checks.append(f"PASS: hints.md contains boundary phrase '{boundary_phrase}'")

    # 3. Run normal suite in temporary copy
    normal_proc, normal_summary = run_gradle_in_temp(
        exercise_dir, solution_rel, test_rel, example_rel, env, enable_selected=False
    )
    if normal_proc.returncode != 0:
        raise AssertionError(f"Normal Gradle run failed with rc={normal_proc.returncode}:\n{normal_proc.stdout}\n{normal_proc.stderr}")
    if normal_summary["total"] == 0 or normal_summary["executed"] == 0:
        raise AssertionError(f"Normal Gradle run executed zero tests: {normal_summary}")
    if normal_summary["failures"] != 0 or normal_summary["errors"] != 0:
        raise AssertionError(f"Normal Gradle run had failures/errors: {normal_summary}")

    # 4. Run isolated selected-case verification in temporary copy
    isolated_proc, isolated_summary = run_gradle_in_temp(
        exercise_dir, solution_rel, test_rel, example_rel, env, enable_selected=True
    )
    if isolated_proc.returncode != 0:
        raise AssertionError(f"Isolated Gradle run failed with rc={isolated_proc.returncode}:\n{isolated_proc.stdout}\n{isolated_proc.stderr}")
    if isolated_summary["executed"] != 4 or isolated_summary["passed"] != 4:
        raise AssertionError(f"Expected 4 executed and 4 passed in isolated run, got: {isolated_summary}")
    if isolated_summary["failures"] != 0 or isolated_summary["errors"] != 0:
        raise AssertionError(f"Isolated Gradle run had failures/errors: {isolated_summary}")

    isolated_cases: dict[str, str] = isolated_summary["cases"]  # type: ignore[assignment]
    for case in SELECTED_CASES:
        status = isolated_cases.get(case.display_name)
        if status != "PASSED":
            raise AssertionError(f"Selected case '{case.display_name}' did not pass in isolated run: status={status}")

    # 5. Verify protected files remain unchanged
    hashes_after = {name: sha256_file(p) for name, p in protected_files.items()}
    hash_lines = ["Protected File SHA-256 Verification (before vs after):", ""]
    for name, p in protected_files.items():
        b, a = hashes_before[name], hashes_after[name]
        rel = p.relative_to(repo_root)
        hash_lines.append(f"{name} ({rel}):")
        hash_lines.append(f"  before: {b}")
        hash_lines.append(f"  after:  {a}")
        if b != a:
            raise AssertionError(f"Protected file modified: {rel}")
    hash_lines.append("\nAll protected files unchanged.")

    # 6. Write evidence files
    (work_dir / "tool-versions.txt").write_text(collect_tool_versions(exercise_dir, env), encoding="utf-8")
    (work_dir / "selected-cases.txt").write_text("\n".join(selected_lines) + "\n", encoding="utf-8")
    (work_dir / "test-inputs.txt").write_text("\n".join(input_lines) + "\n", encoding="utf-8")
    (work_dir / "expected-results.txt").write_text(
        "\n".join(
            [
                "Expected Results:",
                "Normal suite (unmodified SchoolTest.java + reference School.java): rc=0, total=19, executed=1, passed=1, failures=0, errors=0, skipped=18",
                "Isolated selected-case suite (3 selected @Disabled removed in temp copy only + reference School.java): rc=0, total=19, executed=4, passed=4, failures=0, errors=0, skipped=15",
                "",
                *[f"- {c.method_name}: {c.expected_summary}" for c in SELECTED_CASES],
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (work_dir / "actual-results.txt").write_text(
        "\n".join(
            [
                "Actual Results:",
                f"Normal suite: rc={normal_proc.returncode}, total={normal_summary['total']}, executed={normal_summary['executed']}, passed={normal_summary['passed']}, failures={normal_summary['failures']}, errors={normal_summary['errors']}, skipped={normal_summary['skipped']}",
                f"Isolated selected-case suite: rc={isolated_proc.returncode}, total={isolated_summary['total']}, executed={isolated_summary['executed']}, passed={isolated_summary['passed']}, failures={isolated_summary['failures']}, errors={isolated_summary['errors']}, skipped={isolated_summary['skipped']}",
                "",
                *[f"- {c.display_name}: {isolated_cases[c.display_name]}" for c in SELECTED_CASES],
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (work_dir / "test-summary.txt").write_text(
        "\n".join(
            [
                "Test Execution Summary (Temp Copies Only):",
                f"Normal suite: rc={normal_proc.returncode}, total={normal_summary['total']}, executed={normal_summary['executed']}, passed={normal_summary['passed']}, failed={normal_summary['failures']}, errors={normal_summary['errors']}, skipped={normal_summary['skipped']}",
                f"Isolated selected-case suite: rc={isolated_proc.returncode}, total={isolated_summary['total']}, executed={isolated_summary['executed']}, passed={isolated_summary['passed']}, failed={isolated_summary['failures']}, errors={isolated_summary['errors']}, skipped={isolated_summary['skipped']}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (work_dir / "reference-test-output.txt").write_text(
        "\n".join(
            [
                "=== NORMAL SUITE (./gradlew test --no-daemon) ===",
                f"return_code: {normal_proc.returncode}",
                "--- stdout ---",
                normal_proc.stdout,
                "--- stderr ---",
                normal_proc.stderr,
                "=== ISOLATED SELECTED-CASE SUITE (./gradlew test --no-daemon) ===",
                f"return_code: {isolated_proc.returncode}",
                "--- stdout ---",
                isolated_proc.stdout,
                "--- stderr ---",
                isolated_proc.stderr,
            ]
        ),
        encoding="utf-8",
    )
    (work_dir / "hashes-before-after.txt").write_text("\n".join(hash_lines) + "\n", encoding="utf-8")
    (work_dir / "hints-validation.txt").write_text("\n".join(hints_checks) + "\n", encoding="utf-8")

    print("R58-T050 check.py: ALL CHECKS PASSED")
    print(f"Normal suite: executed={normal_summary['executed']}, passed={normal_summary['passed']}, skipped={normal_summary['skipped']}")
    print(f"Isolated selected-case suite: executed={isolated_summary['executed']}, passed={isolated_summary['passed']}, skipped={isolated_summary['skipped']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
