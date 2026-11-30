# Baffling Birthdays: Metadata & Path Validation

## 1. Purpose

`exercises/practice/baffling-birthdays/.meta/config.json` declares the file roles
for the `baffling-birthdays` practice exercise. Track tooling (such as
`bin/test-with-test-runner` and Exercism's `configlet`) reads this metadata to
identify which files belong to the learner stub, the test suite, the maintained
reference implementation, and build invalidators.

Validating these declared paths ensures that:

- Every required role is present and uses the expected schema (arrays of
  exercise-relative POSIX paths).
- All declared files actually exist inside `exercises/practice/baffling-birthdays`.
- Malicious or malformed paths (absolute paths, `..` parent traversal, or
  symlinks escaping the exercise directory) are rejected before any runner
  substitutes or executes files.

## 2. File-role map

The table below reflects the actual `files` object parsed from
`exercises/practice/baffling-birthdays/.meta/config.json`:

| Configuration role | Actual configured path | Purpose | Classification |
| --- | --- | --- | --- |
| `solution` | `src/main/java/BafflingBirthdays.java` | Starter stub edited by the learner | Learner-editable |
| `test` | `src/test/java/BafflingBirthdaysTest.java` | JUnit 5 test suite executed against the solution | Canonical/test suite (track-maintained) |
| `example` | `.meta/src/reference/java/BafflingBirthdays.java` | Reference implementation verifying the test suite passes | Maintained reference |
| `invalidator` | `build.gradle` | Gradle build script whose changes invalidate cached test results | Track-maintained build file |
| `editor` | *(not configured)* | Optional role for extra read-only editor files; omitted in this exercise | N/A |

Note: `baffling-birthdays/.meta/config.json` does not declare an `editor` key.
Its four configured roles (`solution`, `test`, `example`, `invalidator`) all
resolve to existing regular files inside `exercises/practice/baffling-birthdays`,
so no modification to `.meta/config.json` was needed.

## 3. Important Java paths

- **Test file**: `exercises/practice/baffling-birthdays/src/test/java/BafflingBirthdaysTest.java`
  - Configured in `.meta/config.json` under `files.test`.
  - When running standalone (`./gradlew test` inside the exercise directory),
    Gradle's default `java` plugin `test` source set compiles `src/test/java`.
  - When running from the multi-project root (`./exercises/gradlew -p exercises :practice:baffling-birthdays:test`),
    `exercises/build.gradle` uses the `copyTestsFilteringIgnores` task to copy
    `src/test/java` into `build/gen/test/java` with `@Disabled` annotations
    stripped so all 17 tests execute.
- **Maintained reference**: `exercises/practice/baffling-birthdays/.meta/src/reference/java/BafflingBirthdays.java`
  - Configured in `.meta/config.json` under `files.example` (not `files.solution`).
  - `bin/test-with-test-runner` reads `files.example[]` and `files.solution[]`
    from `.meta/config.json`, backs up the learner stub, copies the reference
    implementation into `src/main/java/`, runs the test runner, and restores the
    stub afterward.
  - `exercises/build.gradle` points the `main` source set directly to
    `.meta/src/reference/java` for in-repo CI verification, while keeping
    `src/main/java` as the `starterSource` source set.

## 4. Test generation and generated artifacts

- **Canonical test definitions**: `exercises/practice/baffling-birthdays/.meta/tests.toml`
  records the 17 problem-specification test UUIDs and descriptions for this
  exercise.
- **Syncing**: `bin/configlet sync --tests --update --exercise baffling-birthdays`
  updates `.meta/tests.toml` from upstream `problem-specifications`.
- **Java test file**: `src/test/java/BafflingBirthdaysTest.java` implements those
  test cases in JUnit 5 (with the first test enabled and the remaining 16 marked
  `@Disabled("Remove to run test")` for incremental learner progression).
- **Generated build artifacts**: `exercises/practice/baffling-birthdays/build/gen/test/java/`
  is generated at build time by `exercises/build.gradle`'s
  `copyTestsFilteringIgnores` task and must never be hand-edited.

## 5. Path safety

`tools/course_checks/r58-t048.py` enforces strict path containment:

1. **Exercise-relative resolution**: Every path in `files` must be a non-empty
   relative POSIX path resolved against `exercises/practice/baffling-birthdays`.
2. **Absolute path rejection**: Leading `/` or platform-absolute paths are rejected.
3. **Parent traversal rejection**: Any `..` path segment (e.g. `../outside.java`)
   is rejected immediately.
4. **Symlink and normalization containment**: Paths are resolved with
   `Path.resolve()` and checked with `relative_to(exercise_root.resolve())` so
   that symlinks or normalized paths pointing outside the exercise directory fail.
5. **Existence and file-type check**: Every resolved path must exist and be a
   regular file.

## 6. Reproducible validation

Run the reusable repository metadata and path-safety checker from the repository root:

```sh
python3 tools/course_checks/r58-t048.py
```

This validates `.meta/config.json` and runs three temporary invalid-metadata
fixtures (missing reference, missing test, and outside-exercise path).

Run the complete coursework evidence and reference-test checker from the repository root:

```sh
python3 work/R58-T048/check.py
```

Additional modes:
- `python3 work/R58-T048/check.py --include-disabled` runs the full test suite in a separate temporary copy with `@Disabled` annotations stripped.
- `python3 work/R58-T048/check.py --self-test` verifies that `check.py` exits non-zero for the expected reason on broken-reference, zero-test, compile-error, and missing-report-directory failure cases.

This runs `tools/course_checks/r58-t048.py`, verifies the real configuration and
all three invalid fixtures, copies `exercises/practice/baffling-birthdays` into
a disposable temporary directory, substitutes `.meta/src/reference/java/BafflingBirthdays.java`
into `src/main/java/BafflingBirthdays.java` only inside that temporary copy,
executes `./gradlew test`, and parses the JUnit XML report.

## 7. Reference-based testing

To verify the maintained reference without modifying the learner's starter stub
(`src/main/java/BafflingBirthdays.java`) in the working tree, `work/R58-T048/check.py`
copies the entire `baffling-birthdays` exercise (including `.meta`, `.docs`, and
Gradle wrapper files) into a temporary directory, copies the `files.example`
reference into `src/main/java/BafflingBirthdays.java` inside that temporary
directory, runs `./gradlew test`, and parses
`build/test-results/test/TEST-BafflingBirthdaysTest.xml`.

In the unmodified `BafflingBirthdaysTest.java`, 1 test (`oneBirthdateTest`) is
enabled and 16 tests are marked `@Disabled("Remove to run test")`, so standalone
`./gradlew test` executes 1 test and skips 16.

## 8. Maintenance policy

- **Do not** edit `src/main/java/BafflingBirthdays.java` to solve the exercise
  in the repository.
- **Do not** copy `.meta/src/reference/java/BafflingBirthdays.java` into
  `src/main/java/` in the real working tree.
- **Do not** hand-edit `build/` generated artifacts.
- **Do** update `.meta/tests.toml` via `bin/configlet sync` when syncing
  upstream problem specifications, and keep `.meta/config.json` paths
  exercise-relative.
