# Hints

## General

- Binary search assumes the input `List<Integer>` is already sorted in ascending order and narrows the `[left, right]` index range by half on each step.
- When the target value is not present (including when the list is empty or `left > right`), throw `new ValueNotFoundException("Value not in array")`.

## Java-Specific Guidance: Boxed `Integer` Comparisons (`compareTo` vs `==`)

In Java, `BinarySearch` operates on `List<Integer>` and `Integer value` (boxed objects, not primitive `int`s). Comparing two `Integer` objects with `==` checks **reference identity**, not numeric equality.

- Java's `Integer` cache only guarantees object reuse for values in `[-128, 127]`.
- Small test inputs such as `6` or `11` happen to hit the cache, so `a == b` may appear to work.
- Larger values such as `144` (used in the odd-length array test) are distinct `Integer` instances when boxed separately, so `a == b` evaluates to `false` even when their numeric values are equal.
- Always compare boxed `Integer` values with `value.compareTo(element)` (which returns `< 0`, `0`, or `> 0`) or `value.equals(element)`, or unbox to `int` first.

### Standalone Micro-Example

```java
Integer smallA = Integer.valueOf(6);
Integer smallB = Integer.valueOf(6);
Integer largeA = Integer.valueOf(144);
Integer largeB = Integer.valueOf(144);

System.out.println("small == : " + (smallA == smallB));
System.out.println("small compareTo: " + (smallA.compareTo(smallB) == 0));
System.out.println("large == : " + (largeA == largeB));
System.out.println("large compareTo: " + (largeA.compareTo(largeB) == 0));
```

Expected output:

```text
small == : true
small compareTo: true
large == : false
large compareTo: true
```

### Reference

- [Java `Integer.compareTo(Integer)` and `Integer.valueOf(int)` (Java SE 21 API)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Integer.html#valueOf(int))
