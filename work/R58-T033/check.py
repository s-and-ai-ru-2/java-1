#!/usr/bin/env python3
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises/practice/gigasecond"
WORK = REPO / "work/R58-T033"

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
    WORK.mkdir(parents=True, exist_ok=True)
    print("Running check for R58-T033...")

    # Check documentation existence
    hints_file = EXERCISE / ".docs/hints.md"
    maint_file = REPO / "docs/maintenance/gigasecond.md"
    assert hints_file.exists(), "Missing .docs/hints.md"
    assert maint_file.exists(), "Missing docs/maintenance/gigasecond.md"

    java_home = find_java_home()
    env = os.environ.copy()
    if java_home:
        env["JAVA_HOME"] = str(java_home)
        env["PATH"] = str(java_home / "bin") + os.pathsep + env["PATH"]

    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    solution_files = config["files"]["solution"]
    example_files = config["files"]["example"]

    with tempfile.TemporaryDirectory(prefix="r58-t033-") as tmpdir:
        # 1. Verify original reference passes
        scratch = Path(tmpdir) / "gigasecond"
        shutil.copytree(EXERCISE, scratch, symlinks=True)
        for sol, ex in zip(solution_files, example_files):
            shutil.copy2(EXERCISE / ex, scratch / sol)

        # Un-disable tests
        test_file = scratch / "src/test/java/GigasecondTest.java"
        test_file.write_text("\n".join([l for l in test_file.read_text().splitlines() if not l.strip().startswith("@Disabled")]))

        res = subprocess.run(["./gradlew", "test"], cwd=scratch, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"Original reference test failed:\n{res.stdout}"

        # 2. Verify mutant fails
        mutant_src = (scratch / solution_files[0]).read_text().replace("1000000000", "1000000")
        (scratch / solution_files[0]).write_text(mutant_src)

        res_mutant = subprocess.run(["./gradlew", "test"], cwd=scratch, env=env, capture_output=True, text=True)
        assert res_mutant.returncode != 0, "Mutant unexpectedly passed test suite!"

    results = {
        "exercise": "gigasecond",
        "task": "R58-T033",
        "status": "PASS",
        "original_returncode": 0,
        "mutant_returncode": res_mutant.returncode,
        "rejecting_test": "modernTime"
    }
    (WORK / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print("R58-T033 passed: original passed, mutant failed as expected.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
