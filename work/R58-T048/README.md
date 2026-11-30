# R58-T048 — Baffling Birthdays: Metadata & Path Validation

This directory contains the coursework verification script (`check.py`) and
collected evidence for task **R58-T048**.

## Commands

Run the reusable repository checker from the repository root:

```sh
python3 tools/course_checks/r58-t048.py
```

Run the complete coursework evidence checker from the repository root:

```sh
python3 work/R58-T048/check.py
python3 work/R58-T048/check.py --include-disabled
python3 work/R58-T048/check.py --self-test
```

## Files

- `check.py` — Independent verification script that runs `tools/course_checks/r58-t048.py`, tests the real config, tests all three invalid-metadata fixtures, runs `./gradlew test` in a disposable temporary copy with the maintained reference substituted, parses JUnit XML reports, and writes the evidence files below.
- `test-inputs.txt` — Exact commands and fixture inputs used during verification.
- `expected-results.txt` — Independently defined expected outcomes.
- `actual-results.txt` — Observed outcomes and expectation comparison.
- `test-summary.txt` — Parsed JUnit XML test counts and pass/fail status.
- `tool-versions.txt` — Python, Java, javac, Gradle wrapper, and OS versions.
- `config-validation.txt` — Output from validating the real `.meta/config.json`.
- `invalid-fixtures.txt` — Subprocess outputs and return codes for all three invalid fixtures.
- `reference-test-output.txt` — Subprocess output from running `./gradlew test` in the temporary reference-substituted copy.
