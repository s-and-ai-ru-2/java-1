# R58-T049 Evidence: Hello World Isolated Reference Test Runner

This directory contains the automated coursework verification checker and generated evidence for task **R58-T049**.

## Run Verification

From the repository root:

```sh
python3 work/R58-T049/check.py
```

## Files

- `check.py` — Automated verification harness for all scenarios, SHA-256 learner-file protection, cleanup, and interruption handling.
- `test-inputs.txt` — Inputs, protected file paths, and scenario definitions.
- `expected-results.txt` — Independently defined expected outcomes.
- `actual-results.txt` — Observed outcomes recorded by `check.py`.
- `test-summary.txt` — Summary of all scenario assertions.
- `tool-versions.txt` — Recorded OS, Python, Java, javac, and Gradle wrapper versions.
- `real-reference-output.txt` — Output from running the maintained reference in an isolated temporary directory.
- `failing-reference-output.txt` — Output from running a deliberately incorrect compiling reference in an isolated temporary directory.
- `empty-test-output.txt` — Output from running a zero-test selection scenario where Gradle exits 0.
- `hashes-before-after.txt` — SHA-256 hashes of the learner stub, test file, maintained reference, and `.meta/config.json` before and after every scenario.
- `cleanup-verification.txt` — Verification that every disposable temporary directory was removed.
- `interruption-test.txt` — Verification of `SIGINT` handling, child termination, and temporary-directory cleanup.
