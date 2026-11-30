# Maintenance Notes: `isbn-verifier`

## Test Generation & Maintenance Route

Canonical test cases for `isbn-verifier` are defined upstream in Exercism's `problem-specifications` repository and tracked locally in `exercises/practice/isbn-verifier/.meta/tests.toml`.

Because no per-exercise Jinja template is used for `isbn-verifier` in the Java track, test cases in `exercises/practice/isbn-verifier/src/test/java/IsbnVerifierTest.java` are maintained directly in Java test sources conforming to the canonical specifications, alongside track-specific edge-case tests.

### Exact Synchronization / Verification Command
```bash
# Fetch track tooling
bin/fetch-configlet

# Sync canonical case metadata from problem-specifications
bin/configlet sync --exercise isbn-verifier --tests include

# Execute reference verification
cd exercises && ./gradlew :practice:isbn-verifier:test
```

### Input Files & Maintenance Classification
- `exercises/practice/isbn-verifier/.meta/tests.toml`: **Generated / Synchronized** via `configlet sync`; tracks 21 canonical case UUIDs and inclusion toggles.
- `exercises/practice/isbn-verifier/.meta/config.json`: **Maintained by hand**; declares exercise solution, test, and reference files.
- `exercises/practice/isbn-verifier/.meta/src/reference/java/IsbnVerifier.java`: **Maintained by hand**; reference implementation used to validate tests.
- `exercises/practice/isbn-verifier/src/test/java/IsbnVerifierTest.java`: **Maintained by hand / Track test suite**; contains 22 tests (21 matching canonical cases plus 1 track-specific padding test).
- `exercises/practice/isbn-verifier/src/main/java/IsbnVerifier.java`: **Learner stub**; kept unsolved (`UnsupportedOperationException`).

## Anchored Cases Detail

The primary anchor cases verified for contract consistency and reproducibility:

| Canonical UUID | Canonical Description | Test Method | Test Source | Input | Expected Output |
| --- | --- | --- | --- | --- | --- |
| `0caa3eac-d2e3-4c29-8df8-b188bc8c9292` | `valid isbn` | `validIsbnNumber` | Canonical (`tests.toml`) | `"3-598-21508-8"` | `true` |
| `19f76b53-7c24-45f8-87b8-4604d0ccd248` | `invalid isbn check digit` | `invalidIsbnCheckDigit` | Canonical (`tests.toml`) | `"3-598-21508-9"` | `false` |
| `4164bfee-fb0a-4a1c-9f70-64c6a1903dcd` | `valid isbn with a check digit of 10` | `validIsbnNumberWithCheckDigitOfTen` | Canonical (`tests.toml`) | `"3-598-21507-X"` | `true` |

These cases test:
1. Valid standard 10-digit ISBN with hyphen delimiters returning `true`.
2. Check digit invalidity: calculation yields non-zero modulo 11 returning `false`.
3. Check digit `X` correctly representing numeric value 10 returning `true`.

## Full Case-to-Output Mapping for IsbnVerifier

| Canonical UUID | Canonical Description | Test Method | Input | Expected Result |
| --- | --- | --- | --- | --- |
| `0caa3eac-d2e3-4c29-8df8-b188bc8c9292` | `valid isbn` | `validIsbnNumber` | `"3-598-21508-8"` | `true` |
| `19f76b53-7c24-45f8-87b8-4604d0ccd248` | `invalid isbn check digit` | `invalidIsbnCheckDigit` | `"3-598-21508-9"` | `false` |
| `4164bfee-fb0a-4a1c-9f70-64c6a1903dcd` | `valid isbn with a check digit of 10` | `validIsbnNumberWithCheckDigitOfTen` | `"3-598-21507-X"` | `true` |
| `Track-specific (Hand-maintained)` | `valid isbn with check digit padded with letters is invalid` | `validIsbnNumberWithCheckDigitPaddedWithLettersIsInvalid` | `"ABCDEFG3-598-21507-XQWERTYUI"` | `false` |
| `3ed50db1-8982-4423-a993-93174a20825c` | `check digit is a character other than X` | `checkDigitIsACharacterOtherThanX` | `"3-598-21507-A"` | `false` |
| `9416f4a5-fe01-4b61-a07b-eb75892ef562` | `invalid check digit in isbn is not treated as zero` | `invalidCheckDigitInIsbn` | `"4-598-21507-B"` | `false` |
| `c19ba0c4-014f-4dc3-a63f-ff9aefc9b5ec` | `invalid character in isbn is not treated as zero` | `invalidCharacterInIsbn` | `"3-598-P1581-X"` | `false` |
| `28025280-2c39-4092-9719-f3234b89c627` | `X is only valid as a check digit` | `xIsOnlyValidAsACheckDigit` | `"3-598-2X507-9"` | `false` |
| `8005b57f-f194-44ee-88d2-a77ac4142591` | `only one check digit is allowed` | `onlyOneCheckDigitIsAllowed` | `"3-598-21508-96"` | `false` |
| `fdb14c99-4cf8-43c5-b06d-eb1638eff343` | `X is not substituted by the value 10` | `xIsNotSubstitutedByTheValue10` | `"3-598-2X507-5"` | `false` |
| `f6294e61-7e79-46b3-977b-f48789a4945b` | `valid isbn without separating dashes` | `validIsbnWithoutSeparatingDashes` | `"3598215088"` | `true` |
| `185ab99b-3a1b-45f3-aeec-b80d80b07f0b` | `isbn without separating dashes and X as check digit` | `isbnWithoutSeparatingDashesAndXAsCheckDigit` | `"359821507X"` | `true` |
| `7725a837-ec8e-4528-a92a-d981dd8cf3e2` | `isbn without check digit and dashes` | `isbnWithoutCheckDigitAndDashes` | `"359821507"` | `false` |
| `47e4dfba-9c20-46ed-9958-4d3190630bdf` | `too long isbn and no dashes` | `tooLongIsbnAndNoDashes` | `"3598215078X"` | `false` |
| `737f4e91-cbba-4175-95bf-ae630b41fb60` | `too short isbn` | `tooShortIsbn` | `"00"` | `false` |
| `5458a128-a9b6-4ff8-8afb-674e74567cef` | `isbn without check digit` | `isbnWithoutCheckDigit` | `"3-598-21507"` | `false` |
| `70b6ad83-d0a2-4ca7-a4d5-a9ab731800f7` | `check digit of X should not be used for 0` | `checkDigitOfXShouldNotBeUsedForZero` | `"3-598-21515-X"` | `false` |
| `94610459-55ab-4c35-9b93-ff6ea1a8e562` | `empty isbn` | `emptyIsbn` | `""` | `false` |
| `7bff28d4-d770-48cc-80d6-b20b3a0fb46c` | `input is 9 characters` | `inputIsNineCharacters` | `"134456729"` | `false` |
| `ed6e8d1b-382c-4081-8326-8b772c581fec` | `invalid characters are not ignored after checking length` | `invalidCharactersAreNotIgnoredAfterCheckingLength` | `"3132P34035"` | `false` |
| `daad3e58-ce00-4395-8a8e-e3eded1cdc86` | `invalid characters are not ignored before checking length` | `invalidCharactersAreNotIgnoredBeforeCheckingLength` | `"3598P215088"` | `false` |
| `fb5e48d8-7c03-4bfb-a088-b101df16fdc3` | `input is too long but contains a valid isbn` | `inputIsTooLongButContainsAValidIsbn` | `"98245726788"` | `false` |

All 22 test cases are verified against the reference implementation in a clean scratch build.
