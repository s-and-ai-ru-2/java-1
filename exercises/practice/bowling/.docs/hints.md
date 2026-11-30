# Hints

## General

- Remember that a strike awards a bonus equal to the sum of the next two rolls, not necessarily the rolls of the single next frame.
- When two or more strikes occur consecutively, the immediately following frame consists of only one roll (10 pins). In this situation, the second bonus roll must be retrieved from the first roll of the subsequent frame rather than attempting to read a non-existent second roll from the next frame.
- Consider testing small sequences such as `[10, 10, 10, 5, 3, 0, 0, ...]` or `[10, 10, 1, 0, 0, ...]`: verify that each strike looks ahead across frame boundaries as needed until two valid bonus rolls are accumulated.
