#!/usr/bin/env python3
"""Work check script for R58-T025 (Measure the scaling of the forth reference)."""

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
EXERCISE = REPO / "exercises/practice/forth"
WORK = REPO / "work/R58-T025"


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


def run_benchmark(scratch_dir: Path, env: dict[str, str]) -> dict[str, dict[str, object]]:
    """Runs empirical benchmark measuring 3 input sizes with 5 repetitions each."""
    bench_source = """
import java.util.*;

public class ForthBenchmark {
    public static void main(String[] args) {
        int[] sizes = {10, 100, 1000};
        for (int size : sizes) {
            int ops = (size - 1) / 2;
            StringBuilder sb = new StringBuilder("1");
            for (int i = 0; i < ops; i++) {
                sb.append(" 1 +");
            }
            List<String> program = Collections.singletonList(sb.toString());
            int expectedResult = ops + 1;

            // Correctness assertion before timing
            ForthEvaluator verifier = new ForthEvaluator();
            List<Integer> verifyRes = verifier.evaluateProgram(program);
            if (verifyRes.size() != 1 || verifyRes.get(0) != expectedResult) {
                throw new AssertionError("Correctness check failed for size " + size);
            }

            // Warmup iterations
            for (int w = 0; w < 5; w++) {
                ForthEvaluator eval = new ForthEvaluator();
                eval.evaluateProgram(program);
            }

            // 5 timed repetitions
            long[] times = new long[5];
            for (int rep = 0; rep < 5; rep++) {
                long start = System.nanoTime();
                ForthEvaluator eval = new ForthEvaluator();
                List<Integer> res = eval.evaluateProgram(program);
                long elapsed = System.nanoTime() - start;
                times[rep] = elapsed;
                if (res.get(0) != expectedResult) {
                    throw new AssertionError("Execution error during timed rep");
                }
            }
            Arrays.sort(times);
            long medianNs = times[2];
            System.out.printf("BENCH_RESULT:%d:%d:%d\\n", size, expectedResult, medianNs);
        }
    }
}
"""
    bench_file = scratch_dir / "src/test/java/ForthBenchmark.java"
    bench_file.write_text(bench_source, encoding="utf-8")

    bin_dir = scratch_dir / "build/bench_bin"
    bin_dir.mkdir(parents=True, exist_ok=True)

    javac = subprocess.run(
        ["javac", "-d", str(bin_dir), "-sourcepath", "src/main/java:src/test/java", str(bench_file)],
        cwd=str(scratch_dir),
        env=env,
        capture_output=True,
        text=True,
    )
    if javac.returncode != 0:
        raise AssertionError(f"Benchmark compilation failed:\n{javac.stderr}")

    java_run = subprocess.run(
        ["java", "-cp", str(bin_dir), "ForthBenchmark"],
        cwd=str(scratch_dir),
        env=env,
        capture_output=True,
        text=True,
    )
    if java_run.returncode != 0:
        raise AssertionError(f"Benchmark execution failed:\n{java_run.stderr}")

    benchmark_results: dict[str, dict[str, object]] = {}
    for line in java_run.stdout.splitlines():
        if line.startswith("BENCH_RESULT:"):
            _, size_s, exp_s, median_s = line.split(":")
            size = int(size_s)
            exp = int(exp_s)
            median_ns = int(median_s)
            benchmark_results[f"size_{size}"] = {
                "token_count": size,
                "expected_result": [exp],
                "median_duration_ns": median_ns,
                "median_duration_ms": round(median_ns / 1_000_000.0, 4),
                "repetitions": 5,
            }
    return benchmark_results


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    print("Running verification check for R58-T025...")

    ref_file = EXERCISE / ".meta/src/reference/java/ForthEvaluator.java"
    maint_file = REPO / "docs/maintenance/forth.md"
    stub_file = EXERCISE / "src/main/java/ForthEvaluator.java"

    # 1. Verify files exist
    if not ref_file.is_file():
        print(f"FAIL: Missing reference file: {ref_file}", file=sys.stderr)
        return 1
    if not maint_file.is_file():
        print(f"FAIL: Missing maintenance file: {maint_file}", file=sys.stderr)
        return 1

    # 2. Verify complexity annotations
    ref_text = ref_file.read_text(encoding="utf-8")
    for keyword in ["Complexity Invariant", "Time Complexity", "Space Complexity", "O(N^2)"]:
        if keyword not in ref_text:
            print(f"FAIL: Expected complexity keyword '{keyword}' missing in ForthEvaluator.java", file=sys.stderr)
            return 1

    # 3. Verify learner stub is unsolved
    if "UnsupportedOperationException" not in stub_file.read_text(encoding="utf-8"):
        print("FAIL: Learner stub appears modified/solved", file=sys.stderr)
        return 1

    # 4. Setup environment
    java_home = find_java_home()
    env = os.environ.copy()
    if java_home:
        env["JAVA_HOME"] = str(java_home)
        env["PATH"] = f"{java_home / 'bin'}:{env.get('PATH', '')}"

    versions = collect_tool_versions(env)

    config = json.loads((EXERCISE / ".meta/config.json").read_text(encoding="utf-8"))
    example_files = config["files"]["example"]

    with tempfile.TemporaryDirectory(prefix="r58-t025-scratch-") as tmpdir:
        scratch = Path(tmpdir) / "forth"
        shutil.copytree(EXERCISE, scratch, ignore=shutil.ignore_patterns("build", ".gradle"))

        # Copy reference sources into scratch src/main/java
        for ex in example_files:
            src_ex = scratch / ex
            dst = scratch / "src/main/java" / src_ex.name
            shutil.copy2(src_ex, dst)

        # Strip @Disabled in scratch test file
        test_file = scratch / "src/test/java/ForthEvaluatorTest.java"
        stripped = re.sub(r"^\s*@Disabled.*$\n?", "", test_file.read_text(encoding="utf-8"), flags=re.MULTILINE)
        test_file.write_text(stripped, encoding="utf-8")

        # Run gradle tests
        proc = subprocess.run(
            ["./gradlew", "test", "--no-daemon", "--console=plain"],
            cwd=str(scratch),
            env=env,
            capture_output=True,
            text=True,
        )
        log_out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        (WORK / "check.log").write_text(log_out.strip() + "\n", encoding="utf-8")

        if proc.returncode != 0:
            print("FAIL: Gradle tests failed:\n", log_out, file=sys.stderr)
            return 1

        xml_files = sorted((scratch / "build/test-results/test").glob("TEST-*.xml"))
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
            print(f"FAIL: Test failures: failures={failures}, errors={errors}", file=sys.stderr)
            return 1

        print(f"Reference implementation passed all {total_tests}/{total_tests} canonical tests.")

        # Run benchmarks across 3 sizes with 5 repetitions
        benchmark_results = run_benchmark(scratch, env)
        print("Empirical benchmarks completed successfully across 3 input sizes.")

    evidence = {
        "task": "R58-T025",
        "exercise": "exercises/practice/forth",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS",
        "tool_versions": versions,
        "complexity": {
            "time_complexity": "O(N^2) where N is total token count, due to ArrayList.remove(0) shifts during evaluation",
            "space_complexity": "O(N + U) auxiliary space for tokens list, values stack, and user-defined operators map",
        },
        "learner_stub_status": {
            "src/main/java/ForthEvaluator.java": "unsolved (throws UnsupportedOperationException)"
        },
        "test_counts": {
            "total_canonical_tests": total_tests,
            "passed": total_tests,
            "failures": 0,
            "errors": 0,
            "skipped": 0,
        },
        "empirical_measurements": benchmark_results,
    }

    (WORK / "results.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    summary_lines = [
        "# R58-T025 Verification Evidence",
        "",
        "- Exercise: `exercises/practice/forth`",
        f"- Status: **{evidence['status']}**",
        f"- Canonical tests executed: `{total_tests}/{total_tests}` passed (0 skipped, 0 failed)",
        f"- Learner stub: `{evidence['learner_stub_status']}`",
        f"- Tool versions: `{versions}`",
        "",
        "## Complexity Invariants",
        f"- **Time Complexity**: {evidence['complexity']['time_complexity']}",
        f"- **Space Complexity**: {evidence['complexity']['space_complexity']}",
        "",
        "## Empirical Scaling Benchmark (Median of 5 Repetitions)",
        "",
        "| Input Size | Expected Result | Median Duration |",
        "| --- | --- | --- |",
    ]
    for key, data in benchmark_results.items():
        summary_lines.append(
            f"| {data['token_count']} tokens | `{data['expected_result']}` | {data['median_duration_ms']} ms ({data['median_duration_ns']} ns) |"
        )
    summary_lines.append("")
    summary_lines.append("Algorithm work strictly isolated from JVM startup and Gradle compilation overhead.")

    (WORK / "summary.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")

    print("R58-T025 check PASSED: ForthEvaluator complexity study completed and verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
