#!/usr/bin/env python3
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises/practice/list-ops"
WORK = REPO / "work/R58-T034"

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
    print("Running check for R58-T034...")

    ref_file = EXERCISE / ".meta/src/reference/java/ListOps.java"
    assert ref_file.exists(), "Missing reference ListOps.java"
    ref_text = ref_file.read_text()
    assert "accumulator" in ref_text, "Missing refactored identifier 'accumulator'"
    assert "Invariant" in ref_text, "Missing invariant comment in ListOps.java"

    java_home = find_java_home()
    env = os.environ.copy()
    if java_home:
        env["JAVA_HOME"] = str(java_home)
        env["PATH"] = str(java_home / "bin") + os.pathsep + env["PATH"]

    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    solution_files = config["files"]["solution"]
    example_files = config["files"]["example"]

    with tempfile.TemporaryDirectory(prefix="r58-t034-") as tmpdir:
        scratch = Path(tmpdir) / "list-ops"
        shutil.copytree(EXERCISE, scratch, symlinks=True)
        for sol, ex in zip(solution_files, example_files):
            shutil.copy2(EXERCISE / ex, scratch / sol)

        test_file = scratch / "src/test/java/ListOpsTest.java"
        test_file.write_text("\n".join([l for l in test_file.read_text().splitlines() if not l.strip().startswith("@Disabled")]))

        res = subprocess.run(["./gradlew", "test"], cwd=scratch, env=env, capture_output=True, text=True)
        (WORK / "check.log").write_text(res.stdout + "\n" + res.stderr)
        assert res.returncode == 0, f"ListOps tests failed:\n{res.stdout}"

    results = {
        "exercise": "list-ops",
        "task": "R58-T034",
        "status": "PASS",
        "refactor": "Enhanced foldLeft/foldRight clarity and added traversal invariants",
        "gradle_returncode": res.returncode
    }
    (WORK / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print("R58-T034 passed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
