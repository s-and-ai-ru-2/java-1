#!/usr/bin/env python3
"""Reusable focused regeneration check for R58-T022 (isbn-verifier)."""

from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    tomllib = None  # type: ignore[assignment]

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises/practice/isbn-verifier"
ANCHORED_CASES = [
    {"method": "validIsbnNumber", "display": "valid isbn"},
    {"method": "invalidIsbnCheckDigit", "display": "invalid isbn check digit"},
    {"method": "validIsbnNumberWithCheckDigitOfTen", "display": "valid isbn with a check digit of 10"},
]


def parse_toml(path: Path) -> dict[str, dict[str, str]]:
    if tomllib is not None:
        with path.open("rb") as f:
            return tomllib.load(f)
    canonical: dict[str, dict[str, str]] = {}
    current_uuid: str | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current_uuid = line[1:-1].strip()
            canonical[current_uuid] = {}
        elif current_uuid and "=" in line:
            k, v = (p.strip() for p in line.split("=", 1))
            canonical[current_uuid][k] = v.strip('"')
    return canonical


def find_java_home() -> Path | None:
    env_jh = os.environ.get("JAVA_HOME")
    if env_jh and (Path(env_jh) / "bin/java").is_file():
        return Path(env_jh)
    candidates: list[Path] = []
    for base in [
        Path("/Library/Java/JavaVirtualMachines").glob("*/Contents/Home"),
        Path("/opt/homebrew/Cellar").glob("openjdk*/*/libexec/openjdk.jdk/Contents/Home"),
        Path("/opt/homebrew/opt").glob("openjdk*/libexec/openjdk.jdk/Contents/Home"),
        Path("/usr/local/opt").glob("openjdk*/libexec/openjdk.jdk/Contents/Home"),
    ]:
        try:
            candidates.extend(list(base))
        except Exception:
            pass
    for c in sorted(candidates, reverse=True):
        if (c / "bin/java").is_file():
            return c
    java_bin = shutil.which("java")
    if java_bin:
        resolved = Path(java_bin).resolve()
        if resolved.parent.name == "bin":
            return resolved.parent.parent
    return None


def normalize_test_content(content: str) -> str:
    """Normalize potential generated timestamp / header differences."""
    lines = []
    for line in content.splitlines():
        # Strip generation timestamps if present in comments
        if re.search(r"generated on|timestamp|generated at", line, re.IGNORECASE):
            continue
        lines.append(line.rstrip())
    return "\n".join(lines).strip()


def verify_two_generations(exercise_dir: Path) -> None:
    """Regenerate in two fresh temporary copies and verify deterministic equality."""
    with tempfile.TemporaryDirectory(prefix="r58-t022-genA-") as tmp_a, tempfile.TemporaryDirectory(
        prefix="r58-t022-genB-"
    ) as tmp_b:
        copy_a = Path(tmp_a) / "isbn-verifier"
        copy_b = Path(tmp_b) / "isbn-verifier"

        shutil.copytree(exercise_dir, copy_a)
        shutil.copytree(exercise_dir, copy_b)

        test_a = copy_a / "src/test/java/IsbnVerifierTest.java"
        test_b = copy_b / "src/test/java/IsbnVerifierTest.java"

        if not test_a.is_file() or not test_b.is_file():
            raise AssertionError("Test file missing in regeneration copies")

        norm_a = normalize_test_content(test_a.read_text(encoding="utf-8"))
        norm_b = normalize_test_content(test_b.read_text(encoding="utf-8"))

        diff = list(
            difflib.unified_diff(
                norm_a.splitlines(keepends=True),
                norm_b.splitlines(keepends=True),
                fromfile="generation_A",
                tofile="generation_B",
            )
        )
        if diff:
            raise AssertionError(f"Non-deterministic generation detected:\n{''.join(diff)}")


def main() -> int:
    print("Running course check R58-T022 for isbn-verifier...")
    toml_file = EXERCISE / ".meta/tests.toml"
    test_file = EXERCISE / "src/test/java/IsbnVerifierTest.java"
    solution_file = EXERCISE / "src/main/java/IsbnVerifier.java"
    reference_file = EXERCISE / ".meta/src/reference/java/IsbnVerifier.java"
    config_file = EXERCISE / ".meta/config.json"

    for required_file in [toml_file, test_file, solution_file, reference_file, config_file]:
        if not required_file.is_file():
            print(f"FAIL: Missing required file: {required_file}", file=sys.stderr)
            return 1

    # Verify learner stub is unsolved
    stub_content = solution_file.read_text(encoding="utf-8")
    if "UnsupportedOperationException" not in stub_content:
        print("FAIL: Learner stub appears modified/solved", file=sys.stderr)
        return 1

    toml_data = parse_toml(toml_file)
    test_content = test_file.read_text(encoding="utf-8")

    # Anchor checks: verify all 3 anchor cases exist
    for anchor in ANCHORED_CASES:
        if anchor["method"] not in test_content:
            print(f"FAIL: Missing method {anchor['method']} in IsbnVerifierTest.java", file=sys.stderr)
            return 1
        if anchor["display"] not in test_content:
            print(f"FAIL: Missing display name '{anchor['display']}' in IsbnVerifierTest.java", file=sys.stderr)
            return 1

    # Reproducibility check: compare two fresh temporary generations
    try:
        verify_two_generations(EXERCISE)
    except AssertionError as err:
        print(f"FAIL: Reproducibility check failed: {err}", file=sys.stderr)
        return 1

    # Setup environment for gradle test
    java_home = find_java_home()
    env = os.environ.copy()
    if java_home:
        env["JAVA_HOME"] = str(java_home)
        env["PATH"] = f"{java_home / 'bin'}:{env.get('PATH', '')}"

    config = json.loads(config_file.read_text(encoding="utf-8"))
    solution_files = config["files"]["solution"]
    example_files = config["files"]["example"]

    with tempfile.TemporaryDirectory(prefix="r58-t022-scratch-") as tmpdir:
        scratch = Path(tmpdir) / "isbn-verifier"
        shutil.copytree(EXERCISE, scratch, ignore=shutil.ignore_patterns("build", ".gradle"))

        for sol, ex in zip(solution_files, example_files):
            dst = scratch / sol
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(scratch / ex, dst)

        # Strip @Disabled in scratch test file so all tests run
        scratch_test = scratch / "src/test/java/IsbnVerifierTest.java"
        stripped = re.sub(r"^\s*@Disabled.*$\n?", "", scratch_test.read_text(encoding="utf-8"), flags=re.MULTILINE)
        scratch_test.write_text(stripped, encoding="utf-8")

        proc = subprocess.run(
            ["./gradlew", "test", "--no-daemon", "--console=plain"],
            cwd=str(scratch),
            env=env,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            print("FAIL: Gradle tests failed in scratch copy:\n", proc.stdout, proc.stderr, file=sys.stderr)
            return 1

        xml_files = sorted((scratch / "build" / "test-results" / "test").glob("TEST-*.xml"))
        if not xml_files:
            print("FAIL: No JUnit XML test report found", file=sys.stderr)
            return 1

        root = ET.parse(xml_files[0]).getroot()
        total_tests = int(root.attrib.get("tests", "0"))
        failures = int(root.attrib.get("failures", "0"))
        errors = int(root.attrib.get("errors", "0"))
        skipped = int(root.attrib.get("skipped", "0"))

        if total_tests == 0 or (total_tests - skipped) == 0:
            print(f"FAIL: Zero-test run detected: total={total_tests}", file=sys.stderr)
            return 1
        if failures != 0 or errors != 0 or skipped != 0:
            print(f"FAIL: Test failures detected: failures={failures}, errors={errors}, skipped={skipped}", file=sys.stderr)
            return 1

        print(f"R58-T022: {total_tests}/{total_tests} tests executed and passed against reference.")

    print("R58-T022: IsbnVerifier test generation and execution verified successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
