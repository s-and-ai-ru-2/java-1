# Hints

## General

- Store students grouped by their integer grade, and keep track of all enrolled students across the school so you can reject duplicates.
- Returning a `List<String>` from `roster()` and `grade(int grade)` should never return `null` when no students match; return an empty list instead.

## Contract Examples from the Test Suite

The three examples below walk through subtle parts of the Grade School specification using actual cases from `SchoolTest.java`. Any behavior not stated in `.docs/instructions.md` is unspecified and outside the exercise contract.

### 1. `cannotAddSameStudentToMultipleGradesInTheRoster` (`Cannot add same student to multiple grades in the roster`)

- **Input**:
  - `school.add("Blair", 2)`
  - `school.add("James", 2)`
  - `school.add("James", 3)`
  - `school.add("Paul", 3)`
- **Expected result**:
  - `school.add("Blair", 2)` returns `true`
  - `school.add("James", 2)` returns `true`
  - `school.add("James", 3)` returns `false`
  - `school.add("Paul", 3)` returns `true`
- **Why this is expected**:
  - The instructions state that each student cannot be added more than once to a grade or to the roster, and that attempting to add the same student again must indicate that this is incorrect. Because `"James"` is already enrolled in grade `2`, trying to add `"James"` to grade `3` is rejected with `false`, while `"Paul"` is new to the roster and returns `true`.
- **Java connection**:
  - `add(String student, int grade)` returns a `boolean`. If you store grades in a `Map<Integer, Set<String>>` (or `SortedMap<Integer, SortedSet<String>>`), checking only `map.get(grade).contains(student)` is not enough—you must check across all grades in the school before inserting.
- **Contract boundary**:
  - Do not throw an exception when a duplicate student is added; the Java method signature uses `boolean` (`false`) to signal rejection.
  - The specification does not define `null` or empty student names, case-insensitive or whitespace-normalized name matching, or moving a student from one grade to another. Do not infer extra validation or normalization rules from the reference implementation alone.

### 2. `studentsAreSortedByGradeAndThenByNameInTheRoster` (`Students are sorted by grades and then by name in the roster`)

- **Input**:
  - `school.add("Peter", 2)`
  - `school.add("Anna", 1)`
  - `school.add("Barb", 1)`
  - `school.add("Zoe", 2)`
  - `school.add("Alex", 2)`
  - `school.add("Jim", 3)`
  - `school.add("Charlie", 1)`
  - `school.roster()`
- **Expected result**:
  - `school.roster()` returns `["Anna", "Barb", "Charlie", "Alex", "Peter", "Zoe", "Jim"]`
- **Why this is expected**:
  - The instructions require `roster()` to return all enrolled students ordered first by grade ascending (`1, 2, 3, ...`) and then alphabetically by name within each grade, regardless of the order in which `add` was called.
- **Java connection**:
  - `roster()` returns a flat `List<String>` containing names across all grades. Using a `SortedMap<Integer, SortedSet<String>>` (such as `TreeMap<Integer, TreeSet<String>>`) keeps grade keys sorted numerically and student names sorted lexicographically (`String`'s natural `Comparable` order), or you can sort grades and names when building an `ArrayList<String>`.
- **Contract boundary**:
  - Only ascending grade order and alphabetical name order within each grade are required.
  - The specification does not define locale-specific collation, case-insensitive sorting, negative or zero grades, or whether the returned `List<String>` must be unmodifiable.

### 3. `gradeIsEmptyIfNoStudentsInThatGrade` (`Grade is empty if no students in that grade`)

- **Input**:
  - `school.add("Peter", 2)`
  - `school.add("Zoe", 2)`
  - `school.add("Alex", 2)`
  - `school.add("Jim", 3)`
  - `school.grade(1)`
- **Expected result**:
  - `school.grade(1)` returns an empty list (`[]`)
- **Why this is expected**:
  - Asking for the students enrolled in grade `1` when only grades `2` and `3` have students must produce an empty list because no students are enrolled in grade `1`.
- **Java connection**:
  - `grade(int grade)` returns `List<String>`. Looking up an absent grade key in a `Map` yields `null` if you use `map.get(grade)` directly; use `map.getOrDefault(...)` (or return `List.of()` / `new ArrayList<>()`) so an empty `List<String>` is returned instead of `null`.
- **Contract boundary**:
  - The specification does not require throwing an exception for an unpopulated grade, nor does it define special validation or coercion for negative, zero, or out-of-range grade numbers, or mutability guarantees on the returned list.
