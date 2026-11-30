# R58-T025 Verification Evidence

- Exercise: `exercises/practice/forth`
- Status: **PASS**
- Canonical tests executed: `55/55` passed (0 skipped, 0 failed)
- Learner stub: `{'src/main/java/ForthEvaluator.java': 'unsolved (throws UnsupportedOperationException)'}`
- Tool versions: `{'python': '3.9.6', 'java': 'openjdk version "17.0.21.0.3" 2026-10-24', 'gradle': 'Gradle 9.5.0'}`

## Complexity Invariants
- **Time Complexity**: O(N^2) where N is total token count, due to ArrayList.remove(0) shifts during evaluation
- **Space Complexity**: O(N + U) auxiliary space for tokens list, values stack, and user-defined operators map

## Empirical Scaling Benchmark (Median of 5 Repetitions)

| Input Size | Expected Result | Median Duration |
| --- | --- | --- |
| 10 tokens | `[5]` | 0.2345 ms (234541 ns) |
| 100 tokens | `[50]` | 0.6126 ms (612583 ns) |
| 1000 tokens | `[500]` | 1.3257 ms (1325666 ns) |

Algorithm work strictly isolated from JVM startup and Gradle compilation overhead.
