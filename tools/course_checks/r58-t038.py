#!/usr/bin/env python3
"""Configuration and path checker for exercises/practice/sum-of-multiples."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DEFAULT_EXERCISE_DIR = (
    Path(__file__).resolve().parents[2] / "exercises" / "practice" / "sum-of-multiples"
)
REQUIRED_KEYS = ("solution", "test", "example")
OPTIONAL_FILE_KEYS = ("editor", "invalidator")


def validate_config(exercise_dir: Path, config_path: Path | None = None) -> tuple[bool, list[str], dict]:
    exercise_root = exercise_dir.resolve()
    cfg_file = (config_path or (exercise_root / ".meta" / "config.json")).resolve()
    errors: list[str] = []
    resolved_files: dict[str, list[str]] = {}

    if not cfg_file.is_file():
        return False, [f"missing-config: {cfg_file}"], resolved_files

    data = json.loads(cfg_file.read_text(encoding="utf-8"))
    files_obj = data.get("files")
    if not isinstance(files_obj, dict):
        return False, ["invalid-config: 'files' object missing"], resolved_files

    for req in REQUIRED_KEYS:
        if not files_obj.get(req):
            errors.append(f"missing-role: '{req}' is empty or missing")

    for role in (*REQUIRED_KEYS, *OPTIONAL_FILE_KEYS):
        entries = files_obj.get(role, [])
        if not isinstance(entries, list):
            errors.append(f"invalid-role: '{role}' must be a list")
            continue
        resolved_files[role] = []
        for rel in entries:
            rel_path = Path(rel)
            if rel_path.is_absolute() or ".." in rel_path.parts:
                errors.append(f"outside-exercise: {role} -> {rel}")
                continue
            target = (exercise_root / rel_path).resolve()
            try:
                target.relative_to(exercise_root)
            except ValueError:
                errors.append(f"outside-exercise: {role} -> {rel}")
                continue
            if not target.is_file():
                errors.append(f"missing-{role}: {rel}")
                continue
            resolved_files[role].append(str(target))

    return len(errors) == 0, errors, resolved_files


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate sum-of-multiples .meta/config.json paths.")
    parser.add_argument("--exercise-dir", type=Path, default=DEFAULT_EXERCISE_DIR)
    parser.add_argument("--config", type=Path, default=None)
    args = parser.parse_args()

    ok, errors, resolved = validate_config(args.exercise_dir, args.config)
    if not ok:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1

    print(f"PASS: all declared paths in {(args.config or args.exercise_dir / '.meta' / 'config.json')} resolved inside {args.exercise_dir.resolve()}")
    for role, paths in resolved.items():
        for p in paths:
            print(f"  {role}: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
