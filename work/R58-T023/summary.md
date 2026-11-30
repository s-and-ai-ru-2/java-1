# R58-T023 Verification Evidence

- Exercise: `exercises/practice/bowling`
- Status: **PASS**
- Original tests executed: `31/31` passed (0 failed, 0 skipped)
- Mutant exit code: `1` (rejected by test suite)
- Rejecting test case: `consecutiveStrikesEachGetTheTwoRollBonus` (`consecutive strikes each get the two roll bonus`)
- Rejecting test UUID: `1635e82b-14ec-4cd1-bce4-4ea14bd13a49`
- Learner stub: `{'src/main/java/BowlingGame.java': 'unsolved (throws UnsupportedOperationException)'}`
- Tool versions: `{'python': '3.9.6', 'java': 'openjdk version "17.0.21.0.3" 2026-10-24', 'gradle': 'Gradle 9.5.0'}`

## Deliberate Mutation Detail

```java
// In Frame.java - nextNextRoll()
- return next.isStrike() ? nextNext.first : next.second;
+ return next.second;
```

- **Exposed misconception**: Assuming the two bonus rolls for a strike are always contained in the single following frame (`next.second`), failing when consecutive strikes require looking ahead to the frame after next (`nextNext.first`).
- **Diagnostic input**: `[10, 10, 1, 0, 0, ...]` (expected 33, mutant 32).
