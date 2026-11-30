# Hints

## General

- Normalize the input first by keeping only alphanumeric characters (`Character.isLetterOrDigit`) and converting letters to lower case.
- If the normalized string is empty, the ciphertext is `""`.
- Otherwise, let `len` be the length of the normalized text. Find the smallest `c` such that `r * c >= len`, `c >= r`, and `c - r <= 1`. Using `c = (int) Math.ceil(Math.sqrt(len))` gives the column count, and `r = (int) Math.ceil((double) len / c)` gives the row count.

## Approach Selection

Two common Java representations solve this problem:

1. **Row-segmented `List<String>`**: Slice the normalized string into `r` substrings of length at most `c` stored in a `List<String>`, then iterate column `col` from `0` to `c - 1` across every row segment, appending `' '` when `col >= segment.length()`.
   - *When it is clearer*: Thinking in explicit rows makes it easy to inspect or debug the intermediate rectangle and avoids index arithmetic.
   - *Extra memory / work*: Allocates an `ArrayList<String>` and `r` substring `String` objects on top of the normalized string and output `StringBuilder`.

2. **Index-strided flat traversal**: Keep only the normalized `String` and read each cell `(row, col)` directly via `idx = row * c + col`. If `idx < len`, append `normalized.charAt(idx)`; otherwise append `' '`.
   - *When it is clearer*: Once the rectangle dimensions `r` and `c` are known, a nested `(col, row)` loop maps directly to the output chunk order without building intermediate collections.
   - *Extra memory / work*: Uses `O(1)` auxiliary objects beyond the normalized string and the output `StringBuilder`, avoiding `r` substring allocations.

### Worked Example

Consider `"Chill out."`:

1. Normalize: `"chillout"` (`len = 8`).
2. Dimensions: `c = ceil(sqrt(8)) = 3`, `r = ceil(8 / 3.0) = 3`.
3. Conceptual rectangle (`3 x 3`):
   - Row `0`: `c h i` (indices `0, 1, 2`)
   - Row `1`: `l l o` (indices `3, 4, 5`)
   - Row `2`: `u t  ` (indices `6, 7`, padded at index `8 >= 8`)
4. Read down columns `0..2` separated by spaces: `"clu hlt io "`.
5. Edge cases:
   - `"This is fun!"` normalizes to `"thisisfun"` (`len = 9`, `c = 3`, `r = 3`), filling a perfect square `"tsf hiu isn"` with no trailing padding.
   - `"@1,%!"` normalizes to `"1"` (`len = 1`, `c = 1`, `r = 1`), producing `"1"`.
