# R58-T047: Poker Java Language Hint

## Objective

Help Java learners understand how the `exercises/practice/poker` specification connects to **collection mutation** (`ArrayList` vs. fixed-size `Arrays.asList` and unmodifiable `Collections.singletonList` / `List.of`) as used in the maintained reference `Poker.java` and `PokerTest.java`.

## Deliverables

- `exercises/practice/poker/.docs/hints.md`: Beginner-friendly Java language hint explaining `ArrayList` mutation, its relevance to `Poker.java`, a standalone micro-example, a contrasting `UnsupportedOperationException` pitfall, exact expected outputs, and official Java SE 21 API links.
- `work/R58-T047/PokerLanguageExample.java`: Standalone Java example demonstrating `normal` (`ArrayList`) and `pitfall` (`Arrays.asList` / `Collections.singletonList`) behavior.
- `work/R58-T047/check.py`: Automated Python 3 checker that:
  1. Copies `exercises/practice/poker` into a temporary directory, substitutes `.meta/src/reference/java/Poker.java`, runs `./gradlew test`, and parses JUnit XML reports.
  2. Compiles and runs `PokerLanguageExample.java` in both `normal` and `pitfall` modes, asserting exact output agreement with expected results and `hints.md`.
  3. Saves execution evidence to `work/R58-T047/evidence/`.

## Running the Checker

From the repository root:

```sh
python3 work/R58-T047/check.py
```
