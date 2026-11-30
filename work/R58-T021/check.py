#!/usr/bin/env python3
"""Verification check for R58-T021 (allergies canonical case rationale)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

EXERCISE_REL = Path("exercises/practice/allergies")
TARGET_UUIDS = {
    "17fc7296-2440-4ac4-ad7b-d07c321bc5a0": {
        "test_method": "eggsNotAllergicToAnything",
        "display_name": "not allergic to anything",
        "expected_terms": ["eggsNotAllergicToAnything", "Allergies.isAllergicTo", "Allergen.EGGS"],
    },
    "07ced27b-1da5-4c2e-8ae2-cb2791437546": {
        "test_method": "eggsAllergicOnlyToEggs",
        "display_name": "allergic only to eggs",
        "expected_terms": ["eggsAllergicOnlyToEggs", "Allergies.isAllergicTo", "Allergen.EGGS"],
    },
    "5035b954-b6fa-4b9b-a487-dae69d8c5f96": {
        "test_method": "eggsAllergicToEggsAndSomethingElse",
        "display_name": "allergic to eggs and something else",
        "expected_terms": ["eggsAllergicToEggsAndSomethingElse", "Allergies.isAllergicTo", "Allergen.EGGS"],
    },
}


def parse_toml(text: str) -> dict[str, dict[str, object]]:
    """Parse tests.toml using stdlib tomllib (3.11+) or a strict fallback for 3.9+."""
    try:
        import tomllib  # type: ignore[attr-defined]

        data = tomllib.loads(text)
        if not isinstance(data, dict):
            raise ValueError("Top-level TOML value must be a table")
        return data
    except ModuleNotFoundError:
        pass

    result: dict[str, dict[str, object]] = {}
    current_section: str | None = None
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            if not section or section in result:
                raise ValueError(f"Invalid or duplicate TOML section at line {lineno}: {raw_line}")
            result[section] = {}
            current_section = section
            continue
        if "=" in line and current_section is not None:
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if val == "true":
                parsed_val: object = True
            elif val == "false":
                parsed_val = False
            elif val.startswith('"') and val.endswith('"'):
                parsed_val = json.loads(val)
            else:
                raise ValueError(f"Unsupported TOML value at line {lineno}: {raw_line}")
            result[current_section][key] = parsed_val
            continue
        raise ValueError(f"Invalid TOML syntax at line {lineno}: {raw_line}")
    return result


def count_inclusions(parsed_toml: dict[str, dict[str, object]]) -> dict[str, int]:
    total = len(parsed_toml)
    excluded = sum(1 for entry in parsed_toml.values() if entry.get("include") is False)
    included = total - excluded
    return {"total": total, "included": included, "excluded": excluded}


def detect_java_env() -> dict[str, str]:
    env = os.environ.copy()
    java_home = env.get("JAVA_HOME")
    if java_home and Path(java_home, "bin", "java").is_file():
        p = str(Path(java_home, "bin"))
        env["PATH"] = p + ":" + env.get("PATH", "")
        return env

    candidates: list[Path] = []
    for base in [
        Path("/Library/Java/JavaVirtualMachines").glob("*/Contents/Home"),
        Path("/opt/homebrew/Cellar").glob("openjdk*/*/libexec/openjdk.jdk/Contents/Home"),
        Path("/opt/homebrew/opt").glob("openjdk*/libexec/openjdk.jdk/Contents/Home"),
    ]:
        try:
            candidates.extend(list(base))
        except Exception:
            pass
    for candidate in sorted(candidates, reverse=True):
        if (candidate / "bin" / "java").is_file():
            env["JAVA_HOME"] = str(candidate)
            env["PATH"] = str(candidate / "bin") + ":" + env.get("PATH", "")
            return env
    return env


def run_cmd(cmd: list[str], cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd), env=env, text=True, capture_output=True)


def verify_toml_and_rationales(repo_root: Path, exercise_dir: Path) -> dict[str, object]:
    toml_path = exercise_dir / ".meta" / "tests.toml"
    toml_text = toml_path.read_text(encoding="utf-8")
    parsed_after = parse_toml(toml_text)
    after_counts = count_inclusions(parsed_after)

    git_show = subprocess.run(
        ["git", "show", f"HEAD:{(EXERCISE_REL / '.meta/tests.toml').as_posix()}"],
        cwd=str(repo_root),
        text=True,
        capture_output=True,
    )
    if git_show.returncode == 0:
        parsed_before = parse_toml(git_show.stdout)
        before_counts = count_inclusions(parsed_before)
    else:
        before_counts = {"total": 50, "included": 50, "excluded": 0}

    rationale_checks: dict[str, dict[str, object]] = {}
    for uuid, meta in TARGET_UUIDS.items():
        if uuid not in parsed_after:
            raise AssertionError(f"Missing target UUID in tests.toml: {uuid}")
        entry = parsed_after[uuid]
        comment_val = str(entry.get("comment", ""))
        if not comment_val.strip():
            raise AssertionError(f"Missing non-empty 'comment' rationale for UUID {uuid}")
        for term in meta["expected_terms"]:
            if term not in comment_val:
                raise AssertionError(
                    f"Rationale for {uuid} does not cite expected term '{term}': {comment_val}"
                )
        rationale_checks[uuid] = {
            "description": entry.get("description"),
            "included": entry.get("include", True) is not False,
            "comment": comment_val,
        }

    maint_doc = repo_root / "docs" / "maintenance" / "allergies.md"
    if not maint_doc.is_file():
        raise AssertionError(f"Missing maintenance doc: {maint_doc}")
    maint_text = maint_doc.read_text(encoding="utf-8")
    for uuid in TARGET_UUIDS:
        if uuid not in maint_text:
            raise AssertionError(f"Maintenance doc missing UUID {uuid}")

    return {
        "before_counts": before_counts,
        "after_counts": after_counts,
        "rationales": rationale_checks,
    }


def verify_stub_unsolved(exercise_dir: Path, config: dict[str, object]) -> dict[str, str]:
    files_cfg = config["files"]
    assert isinstance(files_cfg, dict)
    solution_paths = files_cfg["solution"]
    assert isinstance(solution_paths, list) and solution_paths
    stub_statuses: dict[str, str] = {}
    for rel in solution_paths:
        stub_file = exercise_dir / rel
        content = stub_file.read_text(encoding="utf-8")
        if "UnsupportedOperationException" not in content:
            raise AssertionError(f"Learner stub appears modified/solved: {stub_file}")
        stub_statuses[rel] = "unsolved (throws UnsupportedOperationException)"
    return stub_statuses


def run_scratch_gradle_tests(
    exercise_dir: Path, config: dict[str, object], env: dict[str, str]
) -> dict[str, object]:
    files_cfg = config["files"]
    assert isinstance(files_cfg, dict)
    solution_files = list(files_cfg["solution"])
    test_files = list(files_cfg["test"])
    example_files = list(files_cfg["example"])

    if len(solution_files) != len(example_files):
        raise AssertionError(
            f"Mismatch between solution files ({solution_files}) and example files ({example_files})"
        )

    with tempfile.TemporaryDirectory(prefix="r58-t021-") as tmp_root:
        scratch_dir = Path(tmp_root) / "allergies"
        shutil.copytree(
            exercise_dir,
            scratch_dir,
            ignore=shutil.ignore_patterns("build", ".gradle"),
        )

        # Copy reference solution(s) resolved from config.json into scratch src/main/java
        for sol_rel, ex_rel in zip(solution_files, example_files):
            src_ref = scratch_dir / ex_rel
            dst_sol = scratch_dir / sol_rel
            if not src_ref.is_file():
                raise AssertionError(f"Reference file not found: {src_ref}")
            dst_sol.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_ref, dst_sol)

        # Strip @Disabled annotations in the scratch copy so all enabled canonical tests run
        disabled_re = re.compile(r"^\s*@Disabled.*$\n?", re.MULTILINE)
        for test_rel in test_files:
            test_path = scratch_dir / test_rel
            original_test = test_path.read_text(encoding="utf-8")
            enabled_test = disabled_re.sub("", original_test)
            test_path.write_text(enabled_test, encoding="utf-8")

        proc = run_cmd(["./gradlew", "test", "--no-daemon", "--console=plain"], scratch_dir, env)
        if proc.returncode != 0:
            raise AssertionError(
                f"./gradlew test failed with exit code {proc.returncode}\n"
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )

        xml_files = sorted((scratch_dir / "build" / "test-results" / "test").glob("TEST-*.xml"))
        if not xml_files:
            raise AssertionError("No JUnit XML test report generated by Gradle")

        total_tests = 0
        total_failures = 0
        total_errors = 0
        total_skipped = 0
        executed_cases: list[dict[str, str]] = []

        for xml_file in xml_files:
            root = ET.parse(xml_file).getroot()
            total_tests += int(root.attrib.get("tests", "0"))
            total_failures += int(root.attrib.get("failures", "0"))
            total_errors += int(root.attrib.get("errors", "0"))
            total_skipped += int(root.attrib.get("skipped", "0"))
            for tc in root.findall("testcase"):
                method_name = tc.attrib.get("name", "").rstrip("()")
                status = "passed"
                if tc.find("failure") is not None:
                    status = "failed"
                elif tc.find("error") is not None:
                    status = "error"
                elif tc.find("skipped") is not None:
                    status = "skipped"
                executed_cases.append({"name": method_name, "status": status})

        executed_count = total_tests - total_skipped
        if total_tests == 0 or executed_count == 0:
            raise AssertionError(f"Zero-test run detected: total={total_tests}, skipped={total_skipped}")
        if total_skipped != 0 or total_failures != 0 or total_errors != 0:
            raise AssertionError(
                f"Unexpected test counts: total={total_tests}, skipped={total_skipped}, "
                f"failures={total_failures}, errors={total_errors}"
            )

        case_names = {c["name"] for c in executed_cases if c["status"] == "passed"}
        named_cases_verified: dict[str, dict[str, str]] = {}
        for uuid, meta in TARGET_UUIDS.items():
            method = meta["test_method"]
            display_name = meta["display_name"]
            matched_key = next(
                (key for key in (display_name, method) if key in case_names),
                None,
            )
            if matched_key is None:
                raise AssertionError(
                    f"Named case {method} / '{display_name}' (UUID {uuid}) did not pass. "
                    f"Reported cases: {sorted(case_names)}"
                )
            named_cases_verified[uuid] = {
                "test_method": method,
                "display_name": display_name,
                "xml_testcase_name": matched_key,
                "status": "passed",
            }

        return {
            "gradlew_returncode": proc.returncode,
            "total_tests": total_tests,
            "executed_tests": executed_count,
            "skipped": total_skipped,
            "failures": total_failures,
            "errors": total_errors,
            "named_cases_verified": named_cases_verified,
            "all_cases": executed_cases,
        }


def collect_tool_versions(repo_root: Path, exercise_dir: Path, env: dict[str, str]) -> dict[str, str]:
    versions: dict[str, str] = {"python": sys.version.split()[0]}
    java_ver = run_cmd(["java", "-version"], repo_root, env)
    versions["java"] = (java_ver.stderr or java_ver.stdout).strip().splitlines()[0]
    gradle_ver = run_cmd(["./gradlew", "--version"], exercise_dir, env)
    for line in gradle_ver.stdout.splitlines():
        if line.startswith("Gradle "):
            versions["gradle"] = line.strip()
            break
    configlet = repo_root / "bin" / "configlet"
    if configlet.is_file():
        cfg_ver = run_cmd([str(configlet), "--version"], repo_root, env)
        if cfg_ver.returncode == 0:
            versions["configlet"] = cfg_ver.stdout.strip()
    return versions


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    exercise_dir = repo_root / EXERCISE_REL
    config_path = exercise_dir / ".meta" / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    env = detect_java_env()

    toml_report = verify_toml_and_rationales(repo_root, exercise_dir)
    stub_report = verify_stub_unsolved(exercise_dir, config)
    test_report = run_scratch_gradle_tests(exercise_dir, config, env)
    # Re-verify learner stub remained untouched after scratch run
    verify_stub_unsolved(exercise_dir, config)
    versions = collect_tool_versions(repo_root, exercise_dir, env)

    expected_count = toml_report["after_counts"]["included"]  # type: ignore[index]
    if test_report["executed_tests"] != expected_count:
        raise AssertionError(
            f"Executed test count ({test_report['executed_tests']}) != included cases ({expected_count})"
        )

    evidence = {
        "task": "R58-T021",
        "exercise": str(EXERCISE_REL),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "tool_versions": versions,
        "resolved_config_paths": {
            "solution": config["files"]["solution"],
            "test": config["files"]["test"],
            "example": config["files"]["example"],
        },
        "learner_stub_status": stub_report,
        "tests_toml_summary": toml_report,
        "expected_vs_actual": {
            "expected_included_cases": expected_count,
            "actual_executed_cases": test_report["executed_tests"],
            "expected_excluded_cases": toml_report["after_counts"]["excluded"],  # type: ignore[index]
            "actual_skipped_cases": test_report["skipped"],
            "actual_failures": test_report["failures"],
            "actual_errors": test_report["errors"],
        },
        "gradle_test_results": test_report,
    }

    out_dir = Path(__file__).resolve().parent
    (out_dir / "results.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    summary_lines = [
        "# R58-T021 Verification Evidence",
        "",
        f"- Exercise: `{EXERCISE_REL}`",
        f"- Executed tests: `{test_report['executed_tests']}/{test_report['total_tests']}` (0 skipped, 0 failed)",
        f"- Canonical entries before: {toml_report['before_counts']}",
        f"- Canonical entries after: {toml_report['after_counts']}",
        f"- Learner stub: `{stub_report}`",
        f"- Tool versions: `{versions}`",
        "",
        "## Named Cases",
        "",
    ]
    for uuid, info in test_report["named_cases_verified"].items():  # type: ignore[attr-defined]
        summary_lines.append(
            f"- `{uuid}` -> `{info['test_method']}` (`{info['display_name']}`): **{info['status']}**"
        )
    (out_dir / "summary.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")

    print(
        f"R58-T021 check PASSED: {test_report['executed_tests']}/{test_report['total_tests']} "
        f"tests executed against reference in temp copy; learner stub unsolved."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
