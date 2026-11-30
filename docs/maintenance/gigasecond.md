# Maintenance Notes: `gigasecond`

## Mutation Analysis

### Mutant Implementation
```java
// Deliberate mutation in scratch reference:
// Mistakenly treating gigasecond as 10^6 seconds instead of 10^9 seconds
LocalDateTime getDateTime() {
    return moment.plusSeconds(1_000_000L);
}
```

### Rejecting Test Case
- **Canonical UUID**: `92fbe71c-ea52-4fac-bd77-be38023cacf7`
- **Test Method**: `modernTime` (`@DisplayName("date only specification of time")`)
- **Input**: `LocalDate.of(2011, Month.APRIL, 25)`
- **Expected Output**: `LocalDateTime.of(2043, Month.JANUARY, 1, 1, 46, 40)`
- **Mutant Output**: `LocalDateTime.of(2011, Month.MAY, 6, 13, 46, 40)`
- **Result**: Fails assertion immediately because the added duration is off by a factor of 1,000.

## Contract Verification
The reference implementation in `.meta/src/reference/java/Gigasecond.java` passes all 6 canonical test cases in `GigasecondTest.java`. The learner stub remains unsolved throwing `UnsupportedOperationException`.
