# R58-T022 Verification Evidence

- Exercise: `exercises/practice/isbn-verifier`
- Status: **PASS**
- Executed tests: `22/22` (0 skipped, 0 failed)
- Canonical entries in `tests.toml`: 21 (all included)
- Track-specific tests: 1 (`validIsbnNumberWithCheckDigitPaddedWithLettersIsInvalid`)
- Learner stub: `{'src/main/java/IsbnVerifier.java': 'unsolved (throws UnsupportedOperationException)'}`
- Tool versions: `{'python': '3.9.6', 'java': 'openjdk version "17.0.21.0.3" 2026-10-24', 'gradle': 'Gradle 9.5.0'}`

## Anchored Cases Verified

- `validIsbnNumber` (`valid isbn`): **passed**
- `invalidIsbnCheckDigit` (`invalid isbn check digit`): **passed**
- `validIsbnNumberWithCheckDigitOfTen` (`valid isbn with a check digit of 10`): **passed**

## Reproducibility
- Two fresh generation copies yield identical tests after timestamp normalization.
- No cases silently dropped.
