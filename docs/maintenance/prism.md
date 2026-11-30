# Maintenance Notes: `prism`

## Test Generation & Maintenance Route

Prism's canonical data is tracked in `exercises/practice/prism/.meta/tests.toml`, which synchronizes with Exercism problem-specifications. Because no exercise-specific Jinja template is provided for Java, test cases in `exercises/practice/prism/src/test/java/PrismTest.java` are maintained directly to reflect canonical cases.

### Exact Synchronization / Verification Command
```bash
# Fetch track tooling
bin/fetch-configlet

# Sync canonical case metadata
bin/configlet sync --exercise prism --tests include

# Execute reference verification
cd exercises && ./gradlew :practice:prism:test
```

### Input Files
- `exercises/practice/prism/.meta/tests.toml`: Canonical case definitions and inclusion toggles.
- `exercises/practice/prism/.meta/config.json`: File paths for solution, test, and reference files.
- `exercises/practice/prism/.meta/src/reference/java/Prism.java`: Maintained reference implementation.
- `exercises/practice/prism/src/test/java/PrismTest.java`: Java test suite mapped to canonical UUIDs.

## Case-to-Output Mapping for Prism

| Canonical UUID | Canonical Description | Test Method | Key Input / Behavior | Expected Result |
| --- | --- | --- | --- | --- |
| `ec65d3b3-f7bf-4015-8156-0609c141c4c4` | `zero prisms` | `testZeroPrisms` | Laser(0,0,0), [] | `[]` |
| `ec0ca17c-0c5f-44fb-89ba-b76395bdaf1c` | `one prism one hit` | `testOnePrismOneHit` | Laser(0,0,0), [Prism(1,10,0,0)] | `[1]` |
| `0db955f2-0a27-4c82-ba67-197bd6202069` | `one prism zero hits` | `testOnePrismHitsZero` | Laser(0,0,0), [Prism(1,-10,0,0)] | `[]` |
| `8d92485b-ebc0-4ee9-9b88-cdddb16b52da` | `going up zero hits` | `testGoingUpZeroHits` | Laser(0,0,90), [Prism(1,0,-10,0)] | `[]` |
| `78295b3c-7438-492d-8010-9c63f5c223d7` | `going down zero hits` | `testGoingDownZeroHits` | Laser(0,0,270), [Prism(1,0,10,0)] | `[]` |
| `acc723ea-597b-4a50-8d1b-b980fe867d4c` | `going left zero hits` | `testGoingLeftZeroHits` | Laser(0,0,180), [Prism(1,10,0,0)] | `[]` |
| `3f19b9df-9eaa-4f18-a2db-76132f466d17` | `negative angle` | `testNegativeAngle` | Laser(0,0,-45), [Prism(1,10,-10,0)] | `[1]` |
| `96dacffb-d821-4cdf-aed8-f152ce063195` | `large angle` | `testLargeAngle` | Laser(0,0,720), [Prism(1,10,0,0)] | `[1]` |
| `513a7caa-957f-4c5d-9820-076842de113c` | `upward refraction two hits` | `testUpwardReflectionTwoHits` | Laser(0,0,0), [Prism(1,10,0,45), Prism(2,10,10,0)] | `[1, 2]` |
| `d452b7c7-9761-4ea9-81a9-2de1d73eb9ef` | `downward refraction two hits` | `testDownwardReflectionTwoHits` | Laser(0,0,0), [Prism(1,10,0,-45), Prism(2,10,-10,0)] | `[1, 2]` |
| `be1a2167-bf4c-4834-acc9-e4d68e1a0203` | `same prism twice` | `testSamePrismTwice` | Multiple reflections hitting same prism | `[1, 2, 1]` |
| `df5a60dd-7c7d-4937-ac4f-c832dae79e2e` | `simple path` | `testSimplePath` | Path through four boundary prisms | `[1, 2, 3, 4]` |
| `8d9a3cc8-e846-4a3b-a137-4bfc4aa70bd1` | `multiple prisms floating point precision` | `testMultiplePrismsFloatingPointPrecision` | Precise coordinates checking float tolerance | Sequence of hits |
| `e077fc91-4e4a-46b3-a0f5-0ba00321da56` | `complex path with multiple prisms floating point precision` | `testComplexPathWithMultiplePrismsFloatingPointPrecision` | High complexity reflection chain | Full sequence |

All 14 canonical test cases are represented in `PrismTest.java` and verified against the reference implementation.
