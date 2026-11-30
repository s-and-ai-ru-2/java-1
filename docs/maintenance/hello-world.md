# Hello World: Isolated Reference Test Runner

## 1. Purpose

In the Exercism Java track, `exercises/practice/hello-world/src/main/java/Greeter.java`
is the learner-facing starter stub (which intentionally fails the test suite by
returning `"Goodbye, Mars!"`). Modifying that file in the working tree to test
the maintained reference would risk leaking a solved stub into commits or
overwriting learner work.

`tools/course_checks/r58-t049.py` provides a focused, isolated reference test
runner for `hello-world` that copies the exercise into a disposable temporary
directory, substitutes the maintained reference only inside that temporary copy,
runs `./gradlew test`, parses the JUnit XML report, and cleans up afterward.

## 2. Important files

All paths below are relative to the repository root (`exercises/practice/hello-world/`):

| File | Role / `.meta/config.json` key | Purpose |
| --- | --- | --- |
| `.meta/config.json` | Exercise metadata | Declares `files.solution`, `files.test`, `files.example`, and `files.invalidator`. |
| `src/main/java/Greeter.java` | `files.solution` | Learner starter stub (must remain untouched in the repository). |
| `.meta/src/reference/java/Greeter.java` | `files.example` | Maintained reference implementation returning `"Hello, World!"`. |
| `src/test/java/GreeterTest.java` | `files.test` | JUnit 5 + AssertJ test suite (1 enabled test: `testThatGreeterReturnsTheCorrectGreeting` / `@DisplayName("Say Hi!")`). |
| `.meta/tests.toml` | Canonical test metadata | Tracks the canonical problem-specification test UUID (`af9ffe10-dc13-42d8-a742-e7bdafac449d`). |
| `.docs/instructions.md` | Exercise instructions | Learner-facing problem statement. |
| `build.gradle`, `gradlew`, `gradlew.bat`, `gradle/` | `files.invalidator` + Gradle wrapper | Standalone Gradle build configuration (JUnit BOM 5.10.0, AssertJ 3.25.1, Gradle 9.5.0). |

## 3. Reference execution

1. `tools/course_checks/r58-t049.py` locates the repository root and parses
   `exercises/practice/hello-world/.meta/config.json`.
2. It validates that every declared path is exercise-relative, free of `..`
   traversal or escaping symlinks, and points to an existing regular file.
3. It copies the complete `hello-world` directory (including hidden `.meta` and
   `.docs` directories, while excluding any stale `build` or `.gradle` cache)
   into a fresh `tempfile.TemporaryDirectory`.
4. Only inside the temporary copy, it copies `.meta/src/reference/java/Greeter.java`
   (`files.example`) over `src/main/java/Greeter.java` (`files.solution`).
5. It runs `./gradlew --no-daemon test` inside the temporary exercise directory.
6. The temporary directory is always removed in a `try/finally` / context-manager
   block, even on test failures, timeouts, or `SIGINT`/`SIGTERM` interruption.

## 4. Commands

Run the focused isolated reference test from the repository root:

```sh
python3 tools/course_checks/r58-t049.py
```

Run the complete coursework verification suite and regenerate evidence in
`work/R58-T049/`:

```sh
python3 work/R58-T049/check.py
```

## 5. Test reporting

After `./gradlew test` finishes, the runner reads JUnit XML reports from
`build/test-results/test/TEST-*.xml` inside the temporary exercise directory and
reports:

- **Total tests**: Sum of `tests` across `<testsuite>` elements.
- **Executed tests**: `total - skipped`.
- **Passed tests**: `executed - failed - errors`.
- **Failed tests**: Sum of `failures`.
- **Errors**: Sum of `errors`.
- **Skipped tests**: Sum of `skipped`.

Validation fails with a non-zero exit code if:

- `./gradlew test` exits non-zero.
- The JUnit report directory or `TEST-*.xml` files are missing.
- `total == 0` or `executed == 0` (prevents silent false-positives when no tests run).
- `failed > 0` or `errors > 0`.

## 6. Failure scenarios

`work/R58-T049/check.py` verifies three failure modes in addition to the
passing real-reference run:

- **Deliberately failing reference**: Substitutes a compiling temporary `Greeter`
  returning `"Hello, Wrong World!"` and asserts the runner exits non-zero with
  `failed=1`.
- **Empty test selection**: Uses a temporary `build.gradle` test filter
  (`includeTestsMatching "NonExistentGreeterTest*"` with
  `failOnNoMatchingTests = false`) so Gradle exits `0` with zero executed tests,
  and asserts the runner still exits non-zero.
- **Interrupted run**: Sends `SIGINT` to a running runner subprocess after its
  temporary directory is created and asserts child termination, non-zero exit,
  and complete temporary-directory cleanup.

## 7. File protection and cleanup

`work/R58-T049/check.py` computes SHA-256 hashes of:

- `exercises/practice/hello-world/src/main/java/Greeter.java`
- `exercises/practice/hello-world/src/test/java/GreeterTest.java`
- `exercises/practice/hello-world/.meta/src/reference/java/Greeter.java`
- `exercises/practice/hello-world/.meta/config.json`

before and after every scenario (including the interrupted run) and fails
immediately if any hash changes. All temporary directories are created via
`tempfile.TemporaryDirectory` and verified empty after each scenario.

## 8. Tool requirements

- **Python**: Python 3.9+ (uses standard-library modules only; no third-party packages).
- **JDK**: Java 17+ required by Gradle 9.5.0 (verified with Eclipse Temurin JDK 21.0.13.1).
- **Gradle**: Included Gradle wrapper (`exercises/practice/hello-world/gradlew`, Gradle 9.5.0).
