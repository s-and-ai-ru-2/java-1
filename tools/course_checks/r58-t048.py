#!/usr/bin/env python3
"""Reusable metadata and path validation checker for Baffling Birthdays (R58-T048).

Usage:
    python3 tools/course_checks/r58-t048.py
    python3 tools/course_checks/r58-t048.py --skip-fixtures
    python3 tools/course_checks/r58-t048.py --exercise-dir exercises/practice/baffling-birthdays

This script:
1. Parses `exercises/practice/baffling-birthdays/.meta/config.json`.
2. Validates the `files` object schema (`solution`, `test`, `example`, and optional
   `editor` / `invalidator` roles).
3. Resolves all declared paths relative to the exercise directory, rejecting
   absolute paths, parent-directory traversal (`..`), and symlinks or normalized
   paths that escape the exercise root.
4. Verifies that every declared path exists and is a regular file.
5. Independently verifies `src/test/java/BafflingBirthdaysTest.java` (configured
   via `files.test`) and `.meta/src/reference/java/BafflingBirthdays.java`
   (configured via `files.example`, distinct from learner stub `files.solution`).
6. Runs three temporary invalid-metadata fixtures (missing reference file,
   missing test file, and outside-exercise path) and asserts each fails for its
   intended reason.

Exit codes:
    0: All validations and fixture assertions passed.
    1: Configuration parsing error, missing file, invalid/escaping path, or
       fixture assertion failure.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import sys
import tempfile
from typing import Dict, List, Optional, Sequence


REQUIRED_ROLES = ("solution", "test", "example")
OPTIONAL_ROLES = ("editor", "invalidator")
ALLOWED_ROLES = set(REQUIRED_ROLES) | set(OPTIONAL_ROLES)

EXPECTED_TEST_RELPATH = "src/test/java/BafflingBirthdaysTest.java"
EXPECTED_REFERENCE_RELPATH = ".meta/src/reference/java/BafflingBirthdays.java"
EXPECTED_SOLUTION_RELPATH = "src/main/java/BafflingBirthdays.java"


class ValidationError(Exception):
    """Structured validation error carrying category, role, and path."""

    def __init__(self, category: str, message: str, role: Optional[str] = None, path: Optional[str] = None) -> None:
        super().__init__(message)
        self.category = category
        self.role = role
        self.path = path


@dataclass
class RoleCheckResult:
    role: str
    configured_paths: List[str]
    resolved_paths: List[Path]


def find_repo_root(start: Optional[Path] = None) -> Path:
    """Locate the repository root by searching upward for `.git` and `config.json`."""
    current = (start or Path(__file__)).resolve()
    if current.is_file():
        current = current.parent
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists() and (candidate / "config.json").is_file():
            return candidate
    raise ValidationError("repo_root", f"Could not locate repository root from {current}")


def validate_relative_path(raw_path: str, role: str, exercise_root: Path) -> Path:
    """Validate and resolve an exercise-relative path safely inside `exercise_root`."""
    if not isinstance(raw_path, str) or not raw_path.strip() or raw_path != raw_path.strip():
        raise ValidationError("invalid_value", f"Role '{role}' contains an empty or whitespace-padded path: {raw_path!r}", role=role, path=str(raw_path))

    if "\\" in raw_path:
        raise ValidationError("invalid_path", f"Role '{role}' path '{raw_path}' uses backslash separators", role=role, path=raw_path)

    posix_path = PurePosixPath(raw_path)
    win_path = PureWindowsPath(raw_path)
    if posix_path.is_absolute() or win_path.is_absolute() or raw_path.startswith("/"):
        raise ValidationError("outside_exercise", f"Role '{role}' path '{raw_path}' must be exercise-relative, not absolute", role=role, path=raw_path)

    if ".." in posix_path.parts:
        raise ValidationError("path_traversal", f"Role '{role}' path '{raw_path}' contains parent traversal ('..')", role=role, path=raw_path)

    resolved_root = exercise_root.resolve()
    candidate = exercise_root / posix_path

    # Check lexical containment before symlink resolution as well as realpath containment.
    try:
        resolved_candidate = candidate.resolve(strict=False)
    except OSError as exc:
        raise ValidationError("invalid_path", f"Role '{role}' path '{raw_path}' could not be resolved: {exc}", role=role, path=raw_path) from exc

    try:
        resolved_candidate.relative_to(resolved_root)
    except ValueError as exc:
        raise ValidationError(
            "outside_exercise",
            f"Role '{role}' path '{raw_path}' resolves outside exercise directory ({resolved_candidate})",
            role=role,
            path=raw_path,
        ) from exc

    if not resolved_candidate.exists():
        raise ValidationError("missing_file", f"Role '{role}' path '{raw_path}' does not exist at {resolved_candidate}", role=role, path=raw_path)

    if not resolved_candidate.is_file():
        raise ValidationError("not_a_file", f"Role '{role}' path '{raw_path}' is not a regular file at {resolved_candidate}", role=role, path=raw_path)

    return resolved_candidate


def validate_config(config_path: Path, exercise_root: Path, verify_expected_java_paths: bool = True) -> Dict[str, RoleCheckResult]:
    """Parse and validate an exercise `.meta/config.json` file."""
    if not config_path.is_file():
        raise ValidationError("missing_config", f"Configuration file not found: {config_path}")

    try:
        raw_text = config_path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValidationError("malformed_json", f"Malformed JSON in {config_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValidationError("invalid_schema", f"Top-level JSON in {config_path} must be an object, got {type(data).__name__}")

    files_obj = data.get("files")
    if not isinstance(files_obj, dict):
        raise ValidationError("invalid_schema", f"'files' must be a JSON object in {config_path}")

    unknown_roles = set(files_obj.keys()) - ALLOWED_ROLES
    if unknown_roles:
        raise ValidationError("invalid_schema", f"Unexpected role(s) in 'files': {sorted(unknown_roles)}")

    for req_role in REQUIRED_ROLES:
        if req_role not in files_obj:
            raise ValidationError("missing_role", f"Required role '{req_role}' is missing from 'files'")

    results: Dict[str, RoleCheckResult] = {}
    for role, entries in files_obj.items():
        if not isinstance(entries, list):
            raise ValidationError("invalid_schema", f"Role '{role}' must be an array of paths, got {type(entries).__name__}", role=role)
        if role in REQUIRED_ROLES and len(entries) == 0:
            raise ValidationError("empty_role", f"Required role '{role}' must not be empty", role=role)

        resolved_list: List[Path] = []
        for item in entries:
            resolved_list.append(validate_relative_path(item, role, exercise_root))

        results[role] = RoleCheckResult(
            role=role,
            configured_paths=list(entries),
            resolved_paths=resolved_list,
        )

    if verify_expected_java_paths:
        if EXPECTED_SOLUTION_RELPATH not in results["solution"].configured_paths:
            raise ValidationError(
                "missing_expected_path",
                f"Expected learner stub '{EXPECTED_SOLUTION_RELPATH}' in files.solution",
                role="solution",
                path=EXPECTED_SOLUTION_RELPATH,
            )
        if EXPECTED_TEST_RELPATH not in results["test"].configured_paths:
            raise ValidationError(
                "missing_expected_path",
                f"Expected test file '{EXPECTED_TEST_RELPATH}' in files.test",
                role="test",
                path=EXPECTED_TEST_RELPATH,
            )
        if EXPECTED_REFERENCE_RELPATH not in results["example"].configured_paths:
            raise ValidationError(
                "missing_expected_path",
                f"Expected maintained reference '{EXPECTED_REFERENCE_RELPATH}' in files.example",
                role="example",
                path=EXPECTED_REFERENCE_RELPATH,
            )

    return results


def _build_temp_exercise_skeleton(base_dir: Path) -> Path:
    """Create a minimal valid exercise directory inside `base_dir` for fixture tests."""
    ex_dir = base_dir / "baffling-birthdays"
    (ex_dir / "src" / "main" / "java").mkdir(parents=True)
    (ex_dir / "src" / "test" / "java").mkdir(parents=True)
    (ex_dir / ".meta" / "src" / "reference" / "java").mkdir(parents=True)

    (ex_dir / EXPECTED_SOLUTION_RELPATH).write_text("class BafflingBirthdays {}\n", encoding="utf-8")
    (ex_dir / EXPECTED_TEST_RELPATH).write_text("public class BafflingBirthdaysTest {}\n", encoding="utf-8")
    (ex_dir / EXPECTED_REFERENCE_RELPATH).write_text("class BafflingBirthdays {}\n", encoding="utf-8")
    (ex_dir / "build.gradle").write_text("// build.gradle\n", encoding="utf-8")
    (base_dir / "outside.java").write_text("// outside exercise\n", encoding="utf-8")
    return ex_dir


def run_invalid_fixtures() -> List[str]:
    """Run the three required invalid-metadata fixtures in a temporary directory."""
    messages: List[str] = []

    with tempfile.TemporaryDirectory(prefix="r58_t048_fixtures_") as tmp:
        tmp_path = Path(tmp)

        # Fixture 1: Missing reference file
        ex1 = _build_temp_exercise_skeleton(tmp_path / "case1")
        cfg1 = ex1 / ".meta" / "config.json"
        cfg1.write_text(
            json.dumps(
                {
                    "files": {
                        "solution": [EXPECTED_SOLUTION_RELPATH],
                        "test": [EXPECTED_TEST_RELPATH],
                        "example": [".meta/src/reference/java/MissingReference.java"],
                    }
                }
            ),
            encoding="utf-8",
        )
        try:
            validate_config(cfg1, ex1, verify_expected_java_paths=False)
        except ValidationError as exc:
            if exc.category != "missing_file" or exc.role != "example":
                raise ValidationError("fixture_mismatch", f"Missing-reference fixture failed with wrong error: {exc.category} ({exc})")
            messages.append(f"[PASS fixture 1 - missing reference] category={exc.category}: {exc}")
        else:
            raise ValidationError("fixture_mismatch", "Missing-reference fixture unexpectedly passed")

        # Fixture 2: Missing test file
        ex2 = _build_temp_exercise_skeleton(tmp_path / "case2")
        cfg2 = ex2 / ".meta" / "config.json"
        cfg2.write_text(
            json.dumps(
                {
                    "files": {
                        "solution": [EXPECTED_SOLUTION_RELPATH],
                        "test": ["src/test/java/MissingTest.java"],
                        "example": [EXPECTED_REFERENCE_RELPATH],
                    }
                }
            ),
            encoding="utf-8",
        )
        try:
            validate_config(cfg2, ex2, verify_expected_java_paths=False)
        except ValidationError as exc:
            if exc.category != "missing_file" or exc.role != "test":
                raise ValidationError("fixture_mismatch", f"Missing-test fixture failed with wrong error: {exc.category} ({exc})")
            messages.append(f"[PASS fixture 2 - missing test] category={exc.category}: {exc}")
        else:
            raise ValidationError("fixture_mismatch", "Missing-test fixture unexpectedly passed")

        # Fixture 3: Path resolving outside the exercise directory
        ex3 = _build_temp_exercise_skeleton(tmp_path / "case3")
        cfg3 = ex3 / ".meta" / "config.json"
        cfg3.write_text(
            json.dumps(
                {
                    "files": {
                        "solution": ["../outside.java"],
                        "test": [EXPECTED_TEST_RELPATH],
                        "example": [EXPECTED_REFERENCE_RELPATH],
                    }
                }
            ),
            encoding="utf-8",
        )
        try:
            validate_config(cfg3, ex3, verify_expected_java_paths=False)
        except ValidationError as exc:
            if exc.category not in ("path_traversal", "outside_exercise"):
                raise ValidationError("fixture_mismatch", f"Outside-exercise fixture failed with wrong error: {exc.category} ({exc})")
            messages.append(f"[PASS fixture 3 - outside exercise] category={exc.category}: {exc}")
        else:
            raise ValidationError("fixture_mismatch", "Outside-exercise fixture unexpectedly passed")

    return messages


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate Baffling Birthdays .meta/config.json and path safety.")
    parser.add_argument(
        "--exercise-dir",
        type=Path,
        default=None,
        help="Path to the baffling-birthdays exercise directory (default: exercises/practice/baffling-birthdays under repo root).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to .meta/config.json (default: <exercise-dir>/.meta/config.json).",
    )
    parser.add_argument(
        "--skip-fixtures",
        action="store_true",
        help="Skip running the temporary invalid-metadata fixtures.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    try:
        repo_root = find_repo_root()
        exercise_dir = (args.exercise_dir or (repo_root / "exercises" / "practice" / "baffling-birthdays")).resolve()
        config_path = (args.config or (exercise_dir / ".meta" / "config.json")).resolve()

        print(f"Repository root: {repo_root}")
        print(f"Exercise dir:    {exercise_dir}")
        print(f"Config file:     {config_path}")

        results = validate_config(config_path, exercise_dir, verify_expected_java_paths=True)
        for role, info in results.items():
            for rel, res in zip(info.configured_paths, info.resolved_paths):
                print(f"[PASS] role={role} path={rel} -> {res}")

        print(
            "[INFO] Role relationship: files.solution points to the learner stub "
            f"({EXPECTED_SOLUTION_RELPATH}), files.test points to the test suite "
            f"({EXPECTED_TEST_RELPATH}), and files.example points to the maintained "
            f"reference ({EXPECTED_REFERENCE_RELPATH})."
        )

        if not args.skip_fixtures:
            for msg in run_invalid_fixtures():
                print(msg)

        print("ALL CHECKS PASSED")
        return 0
    except ValidationError as exc:
        print(f"[FAIL] category={exc.category} role={exc.role} path={exc.path}: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # pragma: no cover
        print(f"[FAIL] unexpected error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
