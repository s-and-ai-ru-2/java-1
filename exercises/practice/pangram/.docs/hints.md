# Hints

## General

- A pangram must contain all **26** English letters (`a`–`z`), ignoring case, spaces, digits, underscores, and punctuation.
- In Java, `PangramChecker.isPangram(String input)` returns a primitive `boolean`. No character ordering is required, and no exception contract is specified.

## Subtle Contract Cases

### Decision Table

| Test Case (`@DisplayName`) | Input Condition | Expected `isPangram` | Why It Follows from the Specification |
| --- | --- | --- | --- |
| `empty sentence` | `""` (empty string) | `false` | Contains 0 of the 26 required English letters. |
| `with underscores` | `"the_quick_brown_fox_jumps_over_the_lazy_dog"` | `true` | Underscores are non-letter separators and are ignored; all 26 letters `a`–`z` appear. |
| `with numbers` | `"the 1 quick brown fox jumps over the 2 lazy dogs"` | `true` | Digits are non-letter characters and do not disqualify a sentence that has all 26 letters. |
| `missing letters replaced by numbers` | `"7h3 qu1ck brown fox jumps ov3r 7h3 lazy dog"` | `false` | Digits (`7`, `3`, `1`) are not letters and do not stand in for `t`, `e`, or `i`. |
| `mixed case and punctuation` | `"\"Five quacking Zephyrs jolt my wax bed.\""` | `true` | Matching is case-insensitive (`F`/`Z` count as `f`/`z`), and quotes/periods are ignored. |
| `case insensitive` | `"abcdefghijklm ABCDEFGHIJKLM"` | `false` | Case folding maps `A`–`M` onto `a`–`m`, yielding only 13 distinct letters rather than 26. |

### Java Representation Notes

- Filter strictly to ASCII English letters (`'a'`–`'z'` and `'A'`–`'Z'`, or regex `[^a-zA-Z]`) rather than `Character.isLetter`, so digits, underscores, and punctuation are excluded.
- Fold case (for example with `toLowerCase(Locale.ROOT)` or `'A'`/`'a'` offset arithmetic) before deduplicating into a `Set` or tracking a 26-entry `boolean[]` / bitmask.

### Unspecified Outside the Contract

- `null` inputs, non-ASCII / accented Unicode letters (such as `é` or `ß`), and exception behavior are **unspecified** by this exercise's instructions and test suite; do not invent extra exception rules or input coercions beyond the contract above.
