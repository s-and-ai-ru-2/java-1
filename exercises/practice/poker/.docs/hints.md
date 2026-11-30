# Hints

## General

- Group or score each 5-card hand by its category (from high card up to straight flush), then break ties using card frequencies and kicker values.
- Remember that an Ace (`A`) can count as high (`14`, as in `10 J Q K A`) or low (`1`, as in `A 2 3 4 5`), but cannot wrap around in the middle of a straight (such as `Q K A 2 3`).

## Java Language Focus: Collection Mutation (`ArrayList` vs. Fixed-Size and Unmodifiable `List`s)

### What the Construct Is

In Java, [`List<E>`][list-api] is an interface, not a single concrete data structure. Different `List` implementations have different mutability rules:

- [`ArrayList<E>`][arraylist-api] is a **resizable, mutable** list: it supports `add()`, `remove()`, `set()`, and sorting (such as `Collections.sort()`).
- [`Arrays.asList(...)`][arrays-aslist-api] returns a **fixed-size** list backed by an array: `add()` and `remove()` throw `UnsupportedOperationException`, but `set()` and sorting (`Collections.sort()`) are supported (modifying the backing array in place).
- [`Collections.singletonList(...)`][collections-singletonlist-api] and [`List.of(...)`][list-of-api] return **unmodifiable lists**: mutation operations such as `add()`, `remove()`, and `set()` throw `UnsupportedOperationException`.

### Where and Why It Appears in `Poker`

In `PokerTest.java`, tests pass input hands to `new Poker(hands)` using `Collections.singletonList(hand)` and `Arrays.asList(...)`. In the reference `Poker.java`:

- `this.hands` stores the caller's list without mutating it.
- `getBestHands()` allocates a new mutable `List<String> bestHands = new ArrayList<>();` and updates the current winner(s) using `bestHands.add(...)` and `bestHands.set(0, ...)`.
- `getHandRank(String hand)` copies card ranks into new `ArrayList` instances (`values`, `numericalValues`, `counts`) before mutating them with `values.set(i, ...)` and `Collections.sort(numericalValues)`.

`Poker` should avoid structural mutation and avoid modifying caller-owned input lists in place: calling `add()` or `remove()` on `Arrays.asList(...)`, or any mutating operation on `Collections.singletonList(...)` / `List.of(...)`, throws `UnsupportedOperationException`. When you need to build, resize, or reorder a list safely, create a mutable copy with `new ArrayList<>(...)` instead of mutating the caller's list.

### Standalone Micro-Example

The normal case creates a mutable `ArrayList`, replaces the leading hand with `.set(0, ...)`, and appends a tied hand with `.add(...)`. The contrasting pitfall attempts to mutate lists created with `Arrays.asList(...)` and `Collections.singletonList(...)`.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class PokerLanguageExample {
    public static void main(String[] args) {
        // Normal case: mutate a new ArrayList
        List<String> bestHands = new ArrayList<>();
        bestHands.add("4D 5S 6S 8D 3C");
        System.out.println("Initial bestHands: " + bestHands);

        bestHands.set(0, "3S 4S 5D 6H JH");
        System.out.println("After set(0, ...): " + bestHands);

        bestHands.add("3H 4H 5C 6C JD");
        System.out.println("After add(...): " + bestHands);

        // Contrasting pitfall: mutating fixed-size or unmodifiable lists
        List<String> fixedHands = Arrays.asList("4D 5S 6S 8D 3C", "2S 4C 7S 9H 10H");
        try {
            fixedHands.add("3S 4S 5D 6H JH");
        } catch (UnsupportedOperationException e) {
            System.out.println("Calling add() on Arrays.asList(...) threw: " + e.getClass().getName());
        }

        List<String> singleHand = Collections.singletonList("4S 5S 7H 8D JC");
        try {
            singleHand.set(0, "AS KS QS JS 10S");
        } catch (UnsupportedOperationException e) {
            System.out.println("Calling set() on Collections.singletonList(...) threw: " + e.getClass().getName());
        }
    }
}
```

### Expected Output

Normal case:

```text
Initial bestHands: [4D 5S 6S 8D 3C]
After set(0, ...): [3S 4S 5D 6H JH]
After add(...): [3S 4S 5D 6H JH, 3H 4H 5C 6C JD]
```

Contrasting pitfall:

```text
Calling add() on Arrays.asList(...) threw: java.lang.UnsupportedOperationException
Calling set() on Collections.singletonList(...) threw: java.lang.UnsupportedOperationException
```

### Why the Outcomes Differ

`new ArrayList<>()` owns an internal resizable array, so `set()` and `add()` succeed. By contrast, `Arrays.asList(...)` wraps a fixed-length array (so structural changes like `add()` and `remove()` are rejected, even though `set()` and `Collections.sort()` work), and `Collections.singletonList(...)` is an unmodifiable list (so `add()`, `remove()`, and `set()` are all rejected). Whenever you need to build, resize, or reorder a list in `Poker` without affecting the caller's input, create a `new ArrayList<>()` (or copy with `new ArrayList<>(hands)`) instead of mutating the caller-owned list.

### Official Documentation

- [Java `List` Interface (Java SE 21 API)][list-api]
- [Java `ArrayList` Class (Java SE 21 API)][arraylist-api]
- [Java `Arrays.asList` Method (Java SE 21 API)][arrays-aslist-api]

[list-api]: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html
[arraylist-api]: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayList.html
[arrays-aslist-api]: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html#asList(T...)
[collections-singletonlist-api]: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html#singletonList(T)
[list-of-api]: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#of()
