#!/usr/bin/env python3
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    tomllib = None

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises/practice/prism"

def parse_toml(path):
    if tomllib is not None:
        with path.open("rb") as f:
            return tomllib.load(f)
    canonical = {}
    current_uuid = None
    for line in path.read_text().splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            current_uuid = line[1:-1]
            canonical[current_uuid] = {}
        elif current_uuid and "=" in line:
            k, v = (p.strip() for p in line.split("=", 1))
            canonical[current_uuid][k] = v.strip('"')
    return canonical

def find_java_home():
    candidates = [
        Path("/opt/homebrew/opt/openjdk@25/libexec/openjdk.jdk/Contents/Home"),
        Path("/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home"),
        Path("/usr/local/opt/openjdk@25/libexec/openjdk.jdk/Contents/Home"),
        Path("/usr/local/opt/openjdk/libexec/openjdk.jdk/Contents/Home"),
    ]
    for c in candidates:
        if (c / "bin/java").exists():
            return c
    java = shutil.which("java")
    if java:
        resolved = Path(java).resolve()
        if resolved.parent.name == "bin":
            return resolved.parent.parent
    return None

def main():
    print("Running course check R58-T032 for prism...")
    toml_file = EXERCISE / ".meta/tests.toml"
    test_file = EXERCISE / "src/test/java/PrismTest.java"

    if not toml_file.exists():
        print(f"FAIL: Missing {toml_file}")
        return 1
    if not test_file.exists():
        print(f"FAIL: Missing {test_file}")
        return 1

    toml_data = parse_toml(toml_file)
    test_content = test_file.read_text()

    # Anchor checks
    assert "testOnePrismOneHit" in test_content, "Missing testOnePrismOneHit in PrismTest.java"
    assert "one prism one hit" in test_content, "Missing display name 'one prism one hit'"

    # Check Gradle execution in temporary copy with reference
    java_home = find_java_home()
    env = os.environ.copy()
    if java_home:
        env["JAVA_HOME"] = str(java_home)
        env["PATH"] = str(java_home / "bin") + os.pathsep + env["PATH"]

    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    solution_files = config["files"]["solution"]
    example_files = config["files"]["example"]

    with tempfile.TemporaryDirectory(prefix="r58-t032-") as tmpdir:
        scratch = Path(tmpdir) / "prism"
        shutil.copytree(EXERCISE, scratch, symlinks=True)

        for sol, ex in zip(solution_files, example_files):
            shutil.copy2(EXERCISE / ex, scratch / sol)

        # Remove @Disabled in scratch test file so all tests run
        scratch_test = scratch / "src/test/java/PrismTest.java"
        filtered_lines = [
            line for line in scratch_test.read_text().splitlines()
            if not line.strip().startswith("@Disabled")
        ]
        scratch_test.write_text("\n".join(filtered_lines))

        proc = subprocess.run(["./gradlew", "test"], cwd=scratch, env=env, capture_output=True, text=True)
        if proc.returncode != 0:
            print("Gradle tests failed in scratch copy:\n", proc.stdout)
            return 1

    print("R58-T032: Prism test generation and execution verified successfully.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
