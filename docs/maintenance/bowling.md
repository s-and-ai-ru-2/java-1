# Maintenance Notes: `bowling`

## Mutation Analysis

### Mutant Implementation
```java
// Deliberate mutation in scratch reference (Frame.java):
// Mistakenly assuming the second bonus roll of a strike is always the second roll of the next frame,
// ignoring that a subsequent strike requires looking ahead to the frame after next.
private static int nextNextRoll(Frame next, Frame nextNext) {
    // Mutant: ignores next.isStrike() and always reads next.second
    return next.second;
}
```

### Rejecting Test Case
- **Canonical UUID**: `1635e82b-14ec-4cd1-bce4-4ea14bd13a49`
- **Test Method**: `consecutiveStrikesEachGetTheTwoRollBonus`
- **Display Name**: `"consecutive strikes each get the two roll bonus"`
- **Input**:
  ```java
  int[] rolls = {10, 10, 10, 5, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
  ```
- **Expected Output**: `81`
  - Frame 1 (strike): 10 + 10 (Frame 2) + 10 (Frame 3) = 30
  - Frame 2 (strike): 10 + 10 (Frame 3) + 5 (Frame 4 roll 1) = 25
  - Frame 3 (strike): 10 + 5 (Frame 4 roll 1) + 3 (Frame 4 roll 2) = 18
  - Frame 4: 5 + 3 = 8
  - Frames 5–10: 0
  - Total: 30 + 25 + 18 + 8 = 81
- **Mutant Output**: `53`
  - Because `next.second` is 0 for strike frames, the mutant awards only 10 bonus points for Frame 1 and 10 for Frame 2 instead of looking ahead to `nextNext.first`.
- **Result**: Fails assertion `assertThat(game.score()).isEqualTo(81)`.

### Reduced Diagnostic Case
- **Smallest distinguishing input**:
  `rolls = {10, 10, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0}`
- **Expected Score**: `33`
  - Frame 1: 10 + 10 + 1 = 21
  - Frame 2: 10 + 1 + 0 = 11
  - Frame 3: 1 + 0 = 1
  - Total: 33
- **Mutant Score**: `32` (misses the 1 pin from Frame 3 as second bonus on Frame 1)

## Contract Verification
The reference implementation in `.meta/src/reference/java/BowlingGame.java` and `Frame.java` passes all 31 test cases in `BowlingGameTest.java`. The learner stub in `src/main/java/BowlingGame.java` remains unsolved, throwing `UnsupportedOperationException`.
