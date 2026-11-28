# Maintenance Notes: `kindergarten-garden`

## Canonical Case Coverage Summary

- Total canonical entries in `exercises/practice/kindergarten-garden/.meta/tests.toml`: **17**
- Included: **17** (no `include = false` exclusions)
- Excluded: **0**

All 17 canonical cases in `.meta/tests.toml` map 1-to-1 to `@Test` methods in `exercises/practice/kindergarten-garden/src/test/java/KindergartenGardenTest.java`. In the learner-facing test file, 16 tests carry `@Disabled("Remove to run test")` so learners unlock cases incrementally; the track Gradle build (`exercises/build.gradle`) strips `@Disabled` annotations when validating `.meta/src/reference/java/KindergartenGarden.java`.

## Selected UUID Rationales

| Canonical UUID | Canonical Description | Java Test Method (`@DisplayName`) | Status | Rationale & Java Operation |
| --- | --- | --- | --- | --- |
| `1fc316ed-17ab-4fba-88ef-3ae78296b692` | `partial garden -> garden with single student` | `singleStudent` (`"garden with single student"`) | Included | `KindergartenGarden(String garden)` delegates to `DEFAULT_STUDENTS` and sets `newRowLocation = garden.indexOf('\n') + 1` (`3` for `"RC\nGG"`). `getPlantsOfStudent("Alice")` computes `studentPlantsIndex = Arrays.binarySearch(students, "Alice") * PLANTS_PER_STUDENT_PER_ROW` (`0`) and reads 2 cups from each row via `garden.charAt(i)` and `Plant.getPlant(char)`, so partial gardens do not need all 24 cups per row. |
| `acd19dc1-2200-4317-bc2a-08f021276b40` | `partial garden -> different garden with single student` | `singleStudent2` (`"different garden with single student"`) | Included | Uses the same single-student partial-garden indexing (`studentPlantsIndex = 0`, `newRowLocation = 3`) on `"VC\nRC"` to verify `Plant.getPlant(char)` decodes `'V'`, `'C'`, `'R'` rather than hardcoding `"RC\nGG"`. |
| `c376fcc8-349c-446c-94b0-903947315757` | `partial garden -> garden with two students` | `twoStudents` (`"garden with two students"`) | Included | For `"VVCG\nVVRC"` (`newRowLocation = 5`) and `"Bob"`, `Arrays.binarySearch(students, "Bob") * 2` yields `studentPlantsIndex = 2`. `getPlantsOfStudent("Bob")` reads `garden.charAt(2..3)` (`'C'`, `'G'`) and `garden.charAt(7..8)` (`'R'`, `'C'`), verifying the 2-cup-per-student stride on a partial 4-cup-per-row garden. |

## Full Canonical UUID-to-Test Mapping

| Canonical UUID | Canonical Description | Java Test Method | `@DisplayName` | Included |
| --- | --- | --- | --- | --- |
| `1fc316ed-17ab-4fba-88ef-3ae78296b692` | `partial garden -> garden with single student` | `singleStudent` | `garden with single student` | Yes |
| `acd19dc1-2200-4317-bc2a-08f021276b40` | `partial garden -> different garden with single student` | `singleStudent2` | `different garden with single student` | Yes |
| `c376fcc8-349c-446c-94b0-903947315757` | `partial garden -> garden with two students` | `twoStudents` | `garden with two students` | Yes |
| `2d620f45-9617-4924-9d27-751c80d17db9` | `partial garden -> multiple students for the same garden with three students -> second student's garden` | `oneGardenSecondStudent` | `second student's garden` | Yes |
| `57712331-4896-4364-89f8-576421d69c44` | `partial garden -> multiple students for the same garden with three students -> third student's garden` | `oneGardenThirdStudent` | `third student's garden` | Yes |
| `149b4290-58e1-40f2-8ae4-8b87c46e765b` | `full garden -> for Alice, first student's garden` | `fullGardenForAlice` | `for Alice, first student's garden` | Yes |
| `ba25dbbc-10bd-4a37-b18e-f89ecd098a5e` | `full garden -> for Bob, second student's garden` | `fullGardenForBob` | `for Bob, second student's garden` | Yes |
| `566b621b-f18e-4c5f-873e-be30544b838c` | `full garden -> for Charlie` | `fullGardenForCharlie` | `for Charlie` | Yes |
| `3ad3df57-dd98-46fc-9269-1877abf612aa` | `full garden -> for David` | `fullGardenForDavid` | `for David` | Yes |
| `0f0a55d1-9710-46ed-a0eb-399ba8c72db2` | `full garden -> for Eve` | `fullGardenForEve` | `for Eve` | Yes |
| `a7e80c90-b140-4ea1-aee3-f4625365c9a4` | `full garden -> for Fred` | `fullGardenForFred` | `for Fred` | Yes |
| `9d94b273-2933-471b-86e8-dba68694c615` | `full garden -> for Ginny` | `fullGardenForGinny` | `for Ginny` | Yes |
| `f55bc6c2-ade8-4844-87c4-87196f1b7258` | `full garden -> for Harriet` | `fullGardenForHarriet` | `for Harriet` | Yes |
| `759070a3-1bb1-4dd4-be2c-7cce1d7679ae` | `full garden -> for Ileana` | `fullGardenForIleana` | `for Ileana` | Yes |
| `78578123-2755-4d4a-9c7d-e985b8dda1c6` | `full garden -> for Joseph` | `fullGardenForJoseph` | `for Joseph` | Yes |
| `6bb66df7-f433-41ab-aec2-3ead6e99f65b` | `full garden -> for Kincaid, second to last student's garden` | `fullGardenForKincaid` | `for Kincaid, second to last student's garden` | Yes |
| `d7edec11-6488-418a-94e6-ed509e0fa7eb` | `full garden -> for Larry, last student's garden` | `fullGardenForLarry` | `for Larry, last student's garden` | Yes |
