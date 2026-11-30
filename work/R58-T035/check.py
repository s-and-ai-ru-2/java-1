#!/usr/bin/env python3
import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises/practice/strain"
WRAPPER_SRC = REPO / "exercises/practice/gigasecond"
WORK = REPO / "work/R58-T035"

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
    print("Running check for R58-T035...")

    ref_file = EXERCISE / ".meta/src/reference/java/Strain.java"
    assert ref_file.exists(), "Missing reference Strain.java"
    assert "Complexity Invariant" in ref_file.read_text(), "Missing complexity comment adjacent to keep in Strain.java"

    maint_file = REPO / "docs/maintenance/strain.md"
    assert maint_file.exists(), "Missing docs/maintenance/strain.md"

    java_home = find_java_home()
    env = os.environ.copy()
    if java_home:
        env["JAVA_HOME"] = str(java_home)
        env["PATH"] = str(java_home / "bin") + os.pathsep + env["PATH"]

    config = json.loads((EXERCISE / ".meta/config.json").read_text())
    solution_files = config["files"]["solution"]
    example_files = config["files"]["example"]

    with tempfile.TemporaryDirectory(prefix="r58-t035-") as tmpdir:
        scratch = Path(tmpdir) / "strain"
        shutil.copytree(EXERCISE, scratch, symlinks=True)
        for sol, ex in zip(solution_files, example_files):
            shutil.copy2(EXERCISE / ex, scratch / sol)

        # Copy gradle wrapper
        shutil.copy2(WRAPPER_SRC / "gradlew", scratch / "gradlew")
        shutil.copy2(WRAPPER_SRC / "gradlew.bat", scratch / "gradlew.bat")
        shutil.copytree(WRAPPER_SRC / "gradle", scratch / "gradle")

        # Strip @Ignore so all cases execute
        test_file = scratch / "src/test/java/StrainTest.java"
        test_file.write_text("\n".join([l for l in test_file.read_text().splitlines() if not l.strip().startswith("@Ignore")]))

        res = subprocess.run(["./gradlew", "test"], cwd=scratch, env=env, capture_output=True, text=True)
        (WORK / "check.log").write_text(res.stdout + "\n" + res.stderr)
        assert res.returncode == 0, f"Strain tests failed:\n{res.stdout}"

        # Parse test results XML
        test_counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
        xml_root = scratch / "build/test-results/test"
        if xml_root.is_dir():
            for xml_file in xml_root.glob("TEST-*.xml"):
                root = ET.parse(xml_file).getroot()
                for key in test_counts:
                    test_counts[key] += int(root.attrib.get(key, 0))

    results = {
        "exercise": "strain",
        "task": "R58-T035",
        "status": "PASS",
        "named_cases": ["keepEverything", "keepFirstAndLast", "keepNeitherFirstNorLast"],
        "test_counts": test_counts,
        "complexity": "O(N) time, O(K) auxiliary space"
    }
    (WORK / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"R58-T035 passed: {test_counts['tests']} tests passed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
