# Hints

## General

- Model each player's deck as a queue (FIFO): cards are drawn from the front (top) and won piles are appended to the back (bottom).
- Only face cards (`J`, `Q`, `K`, `A`) create payment obligations (`1`, `2`, `3`, `4` cards respectively); all number cards (`2`–`10`) behave identically.
- Check for repeated states at the start of each round so you can detect infinite loops accurately.

## Choosing an Approach

There are two distinct ways to represent the game state and detect infinite loops in Camicia.

### 1. Reference Approach: `Deque<String>` + `HashSet<String>`

The reference approach keeps the original card strings (`"2"`, `"10"`, `"J"`, `"Q"`, `"K"`, `"A"`) in two `ArrayDeque<String>` queues and uses a third `ArrayDeque<String>` for the central pile.

- **Card & Deck Representation:** Cards remain `String` objects inside `ArrayDeque<String>`. Whenever a card is played or inspected, a helper maps `"J"`/`"Q"`/`"K"`/`"A"` to penalties `1`–`4` and treats everything else as `0`.
- **Loop Detection:** At the start of each round, both decks are serialized into a canonical `String` key (for example, `"N|NJN"` where every number card becomes `"N"` and face cards keep their letter), separated by `'|'`. That key is inserted into a `HashSet<String>`. If `seenStates.add(key)` returns `false`, the game has returned to an earlier state and must loop forever.

### 2. Alternative Approach: Encoded `int[]` Ring Buffers + Floyd's Cycle Detection

An alternative approach normalizes cards once at the start and trades extra simulation steps for constant-factor memory overhead:

- **Card & Deck Representation:** Each card string is encoded once at startup into an integer penalty (`0` for `2`–`10`, `1` for `J`, `2` for `Q`, `3` for `K`, `4` for `A`). Because the total number of cards `N` never changes during a game, each player's deck and the central pile can be stored in fixed-capacity `int[]` circular ring buffers of size `N`.
- **Loop Detection:** Instead of storing every visited round in a `HashSet`, Floyd's Tortoise and Hare algorithm runs two independent `GameState` instances:
  1. **Phase 1 (Find cycle or finish):** `tortoise` advances 1 round per step while `hare` advances 2 rounds per step. If `hare` empties a deck, the game is `"finished"`. If `tortoise` and `hare` reach identical deck contents, a loop exists.
  2. **Phase 2 (Find cycle entry `mu`):** Reset `tortoise` to the initial decks and advance both 1 round at a time until they match at the first state in the cycle.
  3. **Phase 3 (Find first repeated state `mu + lambda`):** Keep `tortoise` at the cycle entry and advance `hare` 1 round at a time until it matches `tortoise` again; `hare`'s counters now hold the exact `cards` and `tricks` at the first repetition.

### Worked Example

Consider the looping input:

- `Player A`: `["J", "2", "3"]` → encoded `[1, 0, 0]`
- `Player B`: `["4", "J", "5"]` → encoded `[0, 1, 0]`

1. **Round 1 (A starts):** A plays `J` (penalty 1), B pays `4` (number card) → A wins pile `[J, 4]`.
   - End of Round 1: `A = [2, 3, J, 4]` (`[0, 0, 1, 0]`), `B = [J, 5]` (`[1, 0]`), `cards = 2`, `tricks = 1`.
   - Canonical key: `"NNJN|JN"`.
2. **Round 2 (A starts):** A plays `2`, B plays `J` (penalty 1), A pays `3` → B wins pile `[2, J, 3]`.
   - End of Round 2: `A = [J, 4]` (`[1, 0]`), `B = [5, 2, J, 3]` (`[0, 0, 1, 0]`), `cards = 5`, `tricks = 2`.
   - Canonical key: `"JN|NNJN"`.
3. **Round 3 (B starts):** B plays `5`, A plays `J` (penalty 1), B pays `2` → A wins pile `[5, J, 2]`.
   - End of Round 3: `A = [4, 5, J, 2]` (`[0, 0, 1, 0]`), `B = [J, 3]` (`[1, 0]`), `cards = 8`, `tricks = 3`.
   - Canonical key: `"NNJN|JN"`.

At the start of Round 4, `"NNJN|JN"` (and encoded `[0, 0, 1, 0]` / `[1, 0]`) matches the state at the start of Round 2. Both approaches report `status = "loop"`, `cards = 8`, `tricks = 3`.

### Trade-offs & When to Choose Each

| Dimension | `Deque<String>` + `HashSet<String>` | `int[]` Ring Buffers + Floyd's Cycle Detection |
| :--- | :--- | :--- |
| **Readability** | High; standard collections and direct `String` keys | Moderate; requires ring-buffer indexing and 3-phase cycle logic |
| **Time Complexity** | `O(T * N)` (`T` rounds, `N` cards; `O(N)` string serialization per round) | `O(T * N)` (runs ~3x–4x more round steps on loops/long games, but zero `StringBuilder`/hashing) |
| **Space Complexity** | `O(T * N)` (stores a `String` snapshot for every visited round) | `O(N)` (only two `GameState` copies regardless of how many rounds occur) |
| **Memory Overhead** | Higher (`HashSet` entries, `String` objects, `ArrayDeque` resizing) | Minimal (fixed primitive `int[]` arrays, no per-round heap allocations) |
| **Best Use Case** | Clarity, maintainability, and typical deck sizes | Memory-constrained environments or very long games with thousands of rounds |
