# R58-T050 — Grade School: Contract Examples and Specification-Based Guidance

## Overview

This directory contains the automated verification script and collected evidence for coursework task **R58-T050** on `exercises/practice/grade-school`.

## Note on Selected Cases

The task prompt and GitHub issue `#35` contained malformed test placeholders (`) @Test @DisplayName(; ) @Test @DisplayName(; ) @Test @DisplayName(`). Three subtle contract cases were selected directly from `SchoolTest.java` and `.meta/tests.toml`:

1. `cannotAddSameStudentToMultipleGradesInTheRoster` (`Cannot add same student to multiple grades in the roster`, UUID `7df542f1-57ce-433c-b249-ff77028ec479`)
2. `studentsAreSortedByGradeAndThenByNameInTheRoster` (`Students are sorted by grades and then by name in the roster`, UUID `180a8ff9-5b94-43fc-9db1-d46b4a8c93b6`)
3. `gradeIsEmptyIfNoStudentsInThatGrade` (`Grade is empty if no students in that grade`, UUID `1e0cf06b-26e0-4526-af2d-a2e2df6a51d6`)

## Reproduction

Run from the repository root:

```sh
python3 work/R58-T050/check.py
```

## Evidence Files

- `check.py` — automated Python 3 verification script (runs `./gradlew test` in isolated temporary copies)
- `decision-table.md` — specification-based decision table for the three selected cases
- `selected-cases.txt` — exact method names, `@DisplayName`s, UUIDs, and selection-ambiguity record
- `test-inputs.txt` — exact inputs and operation sequences for the three selected cases
- `expected-results.txt` — independently defined expected outcomes and test counts
- `actual-results.txt` — observed normal-suite and isolated selected-case execution results
- `test-summary.txt` — concise summary of Gradle exit codes and JUnit XML counts
- `reference-test-output.txt` — captured stdout/stderr from normal and isolated temporary Gradle runs
- `hashes-before-after.txt` — SHA-256 hashes of protected files before and after verification
- `hints-validation.txt` — programmatic assertions run against `exercises/practice/grade-school/.docs/hints.md`
- `tool-versions.txt` — Python, Java, javac, Gradle wrapper, and OS versions
