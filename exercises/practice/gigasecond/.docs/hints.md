# Hints

## General

- Remember that a gigasecond is $10^9$ ($1,000,000,000$) seconds, not $10^6$ seconds.
- Java's `java.time.LocalDate` represents a date without time. When converting to a `LocalDateTime`, ensure you anchor it at midnight (`00:00:00`), so that adding $10^9$ seconds properly rolls over both the date and the time of day.
