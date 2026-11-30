#!/usr/bin/env python3
"""Work check script for R58-T023 (Find a test that distinguishes a wrong bowling implementation)."""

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

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises/practice/bowling"
WORK = REPO / "work/R58-T023"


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


def collect_tool_versions(env: dict[str, str]) -> dict[str, str]:
    versions: dict[str, str] = {"python": sys.version.split()[0]}
    try:
        j_res = subprocess.run(["java", "-version"], env=env, capture_output=True, text=True)
        out = j_res.stderr or j_res.stdout
        if out:
            versions["java"] = out.strip().splitlines()[0]
    except Exception:
        pass
    try:
        g_res = subprocess.run(["./gradlew", "--version"], cwd=str(EXERCISE), env=env, capture_output=True, text=True)
        for line in g_res.stdout.splitlines():
            if line.startswith("Gradle "):
                versions["gradle"] = line.strip()
                break
    except Exception:
        pass
    configlet = REPO / "bin/configlet"
    if configlet.is_file():
        try:
            c_res = subprocess.run([str(configlet), "--version"], capture_output=True, text=True)
            if c_res.returncode == 0:
                versions["configlet"] = c_res.stdout.strip()
        except Exception:
            pass
    return versions


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    print("Running verification check for R58-T023...")

    # 1. Verify documentation files
    hints_file = EXERCISE / ".docs/hints.md"
    maint_file = REPO / "docs/maintenance/bowling.md"
    if not hints_file.is_file():
        print(f"FAIL: Missing hints file: {hints_file}", file=sys.stderr)
        return 1
    if not maint_file.is_file():
        print(f"FAIL: Missing maintenance doc: {maint_file}", file=sys.stderr)
        return 1

    hints_text = hints_file.read_text(encoding="utf-8")
    if "strike" not in hints_text.lower():
        print("FAIL: hints.md does not describe strike scoring contract", file=sys.stderr)
        return 1

    maint_text = maint_file.read_text(encoding="utf-8")
    if "consecutiveStrikesEachGetTheTwoRollBonus" not in maint_text:
        print("FAIL: maintenance doc does not cite rejecting test method", file=sys.stderr)
        return 1

    # 2. Verify learner stub remains unsolved
    stub_file = EXERCISE / "src/main/java/BowlingGame.java"
    if "UnsupportedOperationException" not in stub_file.read_text(encoding="utf-8"):
        print("FAIL: Learner stub appears modified/solved", file=sys.stderr)
        return 1

    # 3. Setup environment
    java_home = find_java_home()
    env = os.environ.copy()
    if java_home:
        env["JAVA_HOME"] = str(java_home)
        env["PATH"] = f"{java_home / 'bin'}:{env.get('PATH', '')}"

    versions = collect_tool_versions(env)

    config = json.loads((EXERCISE / ".meta/config.json").read_text(encoding="utf-8"))
    example_files = config["files"]["example"]

    with tempfile.TemporaryDirectory(prefix="r58-t023-scratch-") as tmpdir:
        scratch = Path(tmpdir) / "bowling"
        shutil.copytree(EXERCISE, scratch, ignore=shutil.ignore_patterns("build", ".gradle"))

        # Copy reference sources into scratch src/main/java
        for ex in example_files:
            src_ex = scratch / ex
            dst = scratch / "src/main/java" / src_ex.name
            shutil.copy2(src_ex, dst)

        # Strip @Disabled in scratch test file
        test_file = scratch / "src/test/java/BowlingGameTest.java"
        stripped = re.sub(r"^\s*@Disabled.*$\n?", "", test_file.read_text(encoding="utf-8"), flags=re.MULTILINE)
        test_file.write_text(stripped, encoding="utf-8")

        # --- A. Verify original reference passes all tests ---
        proc_orig = subprocess.run(
            ["./gradlew", "test", "--no-daemon", "--console=plain"],
            cwd=str(scratch),
            env=env,
            capture_output=True,
            text=True,
        )
        if proc_orig.returncode != 0:
            print("FAIL: Original reference failed tests:\n", proc_orig.stdout, proc_orig.stderr, file=sys.stderr)
            return 1

        xml_orig = sorted((scratch / "build/test-results/test").glob("TEST-*.xml"))
        if not xml_orig:
            print("FAIL: No JUnit XML test report found for original run", file=sys.stderr)
            return 1

        root_orig = ET.parse(xml_orig[0]).getroot()
        total_tests = int(root_orig.attrib.get("tests", "0"))
        orig_failures = int(root_orig.attrib.get("failures", "0"))
        orig_errors = int(root_orig.attrib.get("errors", "0"))
        orig_skipped = int(root_orig.attrib.get("skipped", "0"))

        if total_tests == 0 or (total_tests - orig_skipped) == 0:
            print(f"FAIL: Zero-test run detected: total={total_tests}", file=sys.stderr)
            return 1
        if orig_failures != 0 or orig_errors != 0 or orig_skipped != 0:
            print(f"FAIL: Original run had failures={orig_failures}, errors={orig_errors}", file=sys.stderr)
            return 1

        print(f"Original reference passed {total_tests}/{total_tests} tests cleanly.")

        # --- B. Apply deliberate mutation to Frame.java ---
        frame_scratch = scratch / "src/main/java/Frame.java"
        target_code = "return next.isStrike() ? nextNext.first : next.second;"
        mutant_code = "return next.second;"

        orig_src = frame_scratch.read_text(encoding="utf-8")
        if target_code not in orig_src:
            print("FAIL: Target mutation site not found in Frame.java", file=sys.stderr)
            return 1

        frame_scratch.write_text(orig_src.replace(target_code, mutant_code), encoding="utf-8")

        # --- C. Verify mutant fails on rejecting test ---
        proc_mutant = subprocess.run(
            ["./gradlew", "test", "--no-daemon", "--console=plain"],
            cwd=str(scratch),
            env=env,
            capture_output=True,
            text=True,
        )
        if proc_mutant.returncode == 0:
            print("FAIL: Mutant unexpectedly passed test suite!", file=sys.stderr)
            return 1

        xml_mutant = sorted((scratch / "build/test-results/test").glob("TEST-*.xml"))
        root_mut = ET.parse(xml_mutant[0]).getroot()
        mut_failures = int(root_mut.attrib.get("failures", "0"))
        mut_errors = int(root_mut.attrib.get("errors", "0"))

        failed_cases: list[str] = []
        for tc in root_mut.findall("testcase"):
            if tc.find("failure") is not None or tc.find("error") is not None:
                failed_cases.append(tc.attrib.get("name", ""))

        target_test_name = "consecutive strikes each get the two roll bonus"
        if target_test_name not in failed_cases and "consecutiveStrikesEachGetTheTwoRollBonus" not in failed_cases:
            print(f"FAIL: Rejecting case '{target_test_name}' not among failed cases: {failed_cases}", file=sys.stderr)
            return 1

        print(f"Mutant successfully rejected by test: '{target_test_name}' (total failed cases: {len(failed_cases)})")

    # Record outputs and evidence
    evidence = {
        "task": "R58-T023",
        "exercise": "exercises/practice/bowling",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS",
        "tool_versions": versions,
        "learner_stub_status": {
            "src/main/java/BowlingGame.java": "unsolved (throws UnsupportedOperationException)"
        },
        "original_run": {
            "exit_code": proc_orig.returncode,
            "total_tests": total_tests,
            "passed": total_tests,
            "failures": orig_failures,
            "errors": orig_errors,
            "skipped": orig_skipped,
        },
        "mutant_run": {
            "exit_code": proc_mutant.returncode,
            "mutated_file": "Frame.java",
            "mutation_target": target_code,
            "mutation_applied": mutant_code,
            "total_failures": mut_failures + mut_errors,
            "rejecting_test_case": target_test_name,
            "rejecting_test_uuid": "1635e82b-14ec-4cd1-bce4-4ea14bd13a49",
            "rejecting_test_method": "consecutiveStrikesEachGetTheTwoRollBonus",
        },
    }

    (WORK / "results.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    summary_lines = [
        "# R58-T023 Verification Evidence",
        "",
        "- Exercise: `exercises/practice/bowling`",
        f"- Status: **{evidence['status']}**",
        f"- Original tests executed: `{total_tests}/{total_tests}` passed (0 failed, 0 skipped)",
        f"- Mutant exit code: `{proc_mutant.returncode}` (rejected by test suite)",
        "- Rejecting test case: `consecutiveStrikesEachGetTheTwoRollBonus` (`consecutive strikes each get the two roll bonus`)",
        "- Rejecting test UUID: `1635e82b-14ec-4cd1-bce4-4ea14bd13a49`",
        f"- Learner stub: `{evidence['learner_stub_status']}`",
        f"- Tool versions: `{versions}`",
        "",
        "## Deliberate Mutation Detail",
        "",
        "```java",
        "// In Frame.java - nextNextRoll()",
        f"- {target_code}",
        f"+ {mutant_code}",
        "```",
        "",
        "- **Exposed misconception**: Assuming the two bonus rolls for a strike are always contained in the single following frame (`next.second`), failing when consecutive strikes require looking ahead to the frame after next (`nextNext.first`).",
        "- **Diagnostic input**: `[10, 10, 1, 0, 0, ...]` (expected 33, mutant 32).",
    ]
    (WORK / "summary.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")

    log_line = (
        f"Original reference passed {total_tests}/{total_tests} tests.\n"
        f"Mutant rejected by test '{target_test_name}' with {mut_failures + mut_errors} failures.\n"
        "R58-T023 check PASSED.\n"
    )
    (WORK / "check.log").write_text(log_line, encoding="utf-8")

    print("R58-T023 check PASSED: original passed, mutant failed on named assertion.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
