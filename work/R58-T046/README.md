# R58-T046: Alternative Camicia Implementation Analysis

- **Issue:** [s-and-ai-ru-2/java-1#31](https://github.com/s-and-ai-ru-2/java-1/issues/31)
- **Exercise:** `exercises/practice/camicia`
- **Task:** Compare the maintained reference implementation (`exercises/practice/camicia/.meta/src/reference/java/Camicia.java`) with an independently written alternative (`work/R58-T046/Camicia.java`).

## 1. Implementation Comparison

| Dimension | Reference (`Deque<String>` + `HashSet<String>`) | Alternative (`int[]` Ring Buffers + Floyd's Cycle Detection) |
| :--- | :--- | :--- |
| **Card Representation** | Original `String` values (`"2"`–`"10"`, `"J"`, `"Q"`, `"K"`, `"A"`) with repeated `switch` penalty lookups | Encoded once at startup to `int` (`0` for `2`–`10`, `1`–`4` for `J`/`Q`/`K`/`A`) |
| **Deck & Pile Data Structures** | `ArrayDeque<String>` for `deckA`, `deckB`, and `pile` | Fixed-capacity `int[]` circular ring buffers (`IntRingBuffer`) sized to total cards `N` |
| **State Representation** | Canonical `String` built per round (`"N"` for number cards, face letter otherwise, separated by `\|`) | Two `GameState` instances (`tortoise`, `hare`) holding primitive ring buffers and counters |
| **Cycle Detection** | `HashSet<String>` storing every visited round state | 3-phase Floyd's Tortoise and Hare (detect cycle/finish, find entry `mu`, advance `lambda` to `mu + lambda`) |
| **Control Flow** | Outer `while (true)` per round + inner `playRound()` helper returning `RoundResult` | `GameState.stepRound()` state machine driven by 3-phase Floyd loop |
| **Time Complexity** | `O(T * N)` (`T` rounds, `N` cards; `O(N)` string serialization per round) | `O(T * N)` (~3x–4x round steps on loops/long games, zero string allocation/hashing) |
| **Space Complexity** | `O(T * N)` (grows linearly with number of rounds `T`) | `O(N)` (constant number of `GameState` buffers regardless of `T`) |
| **Memory Overhead** | Higher (`HashSet`, `StringBuilder`, `String` keys, `ArrayDeque` resizing) | Minimal (fixed primitive `int[]` arrays, no per-round heap allocations) |
| **Best Use Case** | Clarity, maintainability, and standard Java collections | Memory-constrained environments or very long games with many rounds |

## 2. Automated Verification (`check.py`)

Run from the repository root:

```bash
python3 work/R58-T046/check.py
python3 work/R58-T046/check.py --include-disabled
```

### Actual Test Counts

| Mode | Implementation | Exit Code | Total | Executed | Passed | Failures | Errors | Skipped |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Enabled tests only | Reference | 0 | 28 | 1 | 1 | 0 | 0 | 27 |
| Enabled tests only | Alternative | 0 | 28 | 1 | 1 | 0 | 0 | 27 |
| All tests (`@Disabled` stripped in scratch) | Reference | 0 | 28 | 28 | 28 | 0 | 0 | 0 |
| All tests (`@Disabled` stripped in scratch) | Alternative | 0 | 28 | 28 | 28 | 0 | 0 | 0 |

### Negative Check Verification

Verified in `work/R58-T046/evidence/negative_checks.txt`:
- Unsolved learner stub (`exercises/practice/camicia/src/main/java/Camicia.java`) is rejected with exit code `1`.
- Zero-test runs (`executed=0`) are rejected.
- Non-zero Gradle child exit codes are rejected even if test counts appear positive.

## 3. Tool Versions (Actual Execution)

- **Python:** `Python 3.9.6`
- **Java / JDK:** `openjdk 21.0.13.1 2026-11-17 LTS` (`Temurin-21.0.13.1+2-LTS`)
- **Gradle:** `Gradle 9.5.0` (via `exercises/practice/camicia/gradlew`)

## 4. Evidence Directory

- `work/R58-T046/Camicia.java` — Alternative Java implementation
- `work/R58-T046/check.py` — Python 3 automated comparison harness
- `work/R58-T046/evidence/comparison_enabled.json` — Enabled-only JUnit XML summary & per-case results
- `work/R58-T046/evidence/comparison_all.json` — All 28 test cases JUnit XML summary & per-case results
- `work/R58-T046/evidence/reference_enabled.stdout.txt`, `alternative_enabled.stdout.txt` — Gradle stdout for enabled suite
- `work/R58-T046/evidence/reference_all.stdout.txt`, `alternative_all.stdout.txt` — Gradle stdout for all 28 tests
- `work/R58-T046/evidence/tool_versions.txt` — Exact Python, JDK, and Gradle versions
- `work/R58-T046/evidence/negative_checks.txt` — Rejection checks for stub failure, zero-test run, and non-zero child exit
