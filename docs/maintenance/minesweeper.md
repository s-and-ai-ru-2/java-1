# Maintenance Runner: `minesweeper`

## Purpose

`tools/course_checks/r58-t039.py` runs the `exercises/practice/minesweeper` test suite against the maintained reference implementation (`.meta/src/reference/java/MinesweeperBoard.java`) inside an isolated temporary directory. This keeps the learner starter file (`src/main/java/MinesweeperBoard.java`) unsolved and unmodified.

## Tool Requirements

- **Python 3** (3.9+)
- **JDK** compatible with `exercises/practice/minesweeper/build.gradle` (e.g., OpenJDK 21+)
- **Gradle wrapper** (`exercises/practice/minesweeper/gradlew` and `gradle/`)

## Command

```sh
python3 tools/course_checks/r58-t039.py
```

### Behavior

1. Reads `files.solution`, `files.test`, and `files.example` from `exercises/practice/minesweeper/.meta/config.json`.
2. Copies the exercise directory (including dotfiles) into a temporary directory that is automatically deleted on exit (including on failure).
3. Substitutes `.meta/src/reference/java/MinesweeperBoard.java` into `src/main/java/MinesweeperBoard.java` in the scratch copy and enables `@Disabled` tests.
4. Runs `./gradlew test --no-daemon` in the scratch copy, parses `build/test-results/test/TEST-*.xml`, reports the executed test count, and exits non-zero if Gradle fails, any test fails/errors, or 0 tests are executed.
