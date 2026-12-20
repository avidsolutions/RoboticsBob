# Teaching, recovery and connector assembly

This experiment asks whether a two-joint waypoint policy trained on square carriers can still sort a reflective part and align a new keyed carrier after the camera and socket move. The task runs on the virtual PicoSCARA with OpenCV, CPU PyTorch and MuJoCo. It has no connection to a physical robot. The default run uses **zero human recordings**.

## Run and inspect

From the source root with the project environment active, choose a new local output directory.

```sh
python -B -m enterprise.assembly ../kit-run --seed 42
python -B -m unittest discover -s enterprise_tests -p test_assembly.py -v
```

Open the local HTML files in the resulting directory. No local server or network is needed.

| File | What to inspect |
|---|---|
| `comparison.html` | Scrub the two insertions or jump to the first rim contact. Each projection uses the eight measured corners of the pin in socket coordinates. |
| `failed-grasp/replay.html` and `recovered-grasp/replay.html` | Compare the missed grip and the corrected attempt at the same part. |
| `teach.html` | Record a new set of virtual calibration and joint labels. |
| `benchmark.json` | Inspect each paired observation, route, prediction or refusal, reference position and held-out error. |
| `inspection.json`, `sort.json` and `sequence.json` | Trace negative inspections, the measured destination and ordered work receipts to the simulator reports. |
| `connector/` and `fixed-connector/` | Inspect generated scenes, plans, sampled telemetry, insertion profiles and contact results. |
| `events.json`, `summary.json` and `versions/` | Review the model transition, rollback drill, counters, cost assumptions and active simulation revision. |

## Add operator demonstrations

1. In `teach.html`, click each reference ring to move the simulated tool from the uncorrected observation. Use the arrow keys for 0.05 mm adjustments. Save each pair within 0.15 mm of the reference.
2. Export the 12 pairs as camera corrections, joint demonstrations or both. The user selects the corrected position. The virtual arm computes joint labels by positive-elbow inverse kinematics. Review the files and copy them to a local working directory.
3. Run a separate evaluation. Either optional flag can be omitted. The default analytic waypoint set is always retained, and a supplied correction set replaces the synthetic calibration labels.

```sh
python -B -m enterprise.assembly ../kit-taught --seed 42 \
  --operator-csv ../waypoints.csv --corrections-path ../corrections.json
```

The CSV accepts the header `stage,x_m,y_m,shoulder_rad,elbow_rad` and one pick or place observation per row. The [original teaching contract](learning.md) defines the working regions. At most 704 extra examples fit the 1,024-row training limit. A label must agree with its target to within 0.5 mm. The JSON file must contain 8–128 objects with only the fields `raw_m` (two measured coordinates), `corrected_rad` (two joint angles) and `source` set to `operator`. Keep the provenance and review record separately. The source field is self-declared. The automated tests use fabricated examples. No operator identity or human performance is inferred.

## What changes during learning

The original [imitation learner](learning.md) fits two cubic regressions from 320 analytic demonstrations. Each predicts shoulder and elbow setpoints from a pick or place target. The candidate repeats this fit with any supplied operator waypoints. Grip timing, trajectories, material thresholds and inspection rules remain programmed.

A second camera moves 2.5 mm along X and 21.5 mm along Y with 0.026 rad yaw about the table reference. The stale baseline uses the original mapping. The candidate estimates an affine correction from 12 synthetic pairs by default. It checks coverage, duplicate labels, maximum shift, conditioning, scaling and residuals. Only the moved cell uses the new mapping. In the default experiment the gain comes from this calibration. The original cell keeps its own mapping.

Direct and diffuse synthetic exposures reveal glare on a depth-isolated part. The detector rejects ambiguous, incomplete and inconsistent masks, and routes reflective and matte parts to different bin coordinates. A simulated underside gauge checks a pin silhouette before insertion. A socket marker is observed separately. These controlled fixtures assume a known top-plane scale, part family, registration points and pin profile.

## Seed 42 results and acceptance criteria

| Evidence | Baseline | Candidate |
|---|---:|---:|
| Original cell, 64 positive RGB-D cases | 64 passed | 64 passed |
| Moved cell, 64 positive RGB-D cases | 0 passed, 59 refused | 64 passed |
| Legacy kinematic labels, 128 cases | 0.00521 mm maximum | 0.00521 mm maximum |
| Connector at shifted fixture | Rim contact, stopped | 5.303 mm seated depth |
| Connector axis error at stop or release | 2.826 mm | 0.035 mm |

The 64 coordinates are paired across the two cells and versions. Lighting, highlight width, clutter, position and material vary. The positive score requires both the correct route and a forward-kinematic target within 0.5 mm. A refusal scores zero on a positive case. Maximum error covers commanded cases only. These are waypoint tests. The separate contact trials below use rigid-body dynamics. No training target may coincide with a reserved test point at micrometer resolution.

The candidate must retain the original positive rate, pass at least 98% in both cells, improve the moved-cell rate and keep the legacy maximum within 0.05 mm of the baseline and within 0.5 mm absolute. The three negative fixtures, a missing part, a half-occluded part and a 9 × 7 mm lookalike, all require a hold. Their refusal count stays separate from completed work.

### Contact trials

- Three stale-camera attempts physically miss the simulated carrier. The simulator stops for missing bilateral contact. A reset is allowed only when the part moved at most 0.1 mm horizontally, lift was below 0.5 mm and no unexpected contact occurred. One fresh simulation starts at the measured part location after re-observation and recalibration. All three retries reached the correct bin within 3 mm, including the matte control. Recovery includes an offline correction and a simulated arm reset.
- The ordered kit requires the reflective shield receipt before insertion. Each station runs in its own simulator scene. The receipt chain links the two results to one lot. Before crediting the kit, the evaluator re-reads the simulator reports, checks measured endpoints and contacts, and recomputes the receipt links.
- The connector and corresponding fixture are absent from policy training. Their dimensions are available to the engineering inspection rules. The carrier has a 9 × 6 mm pin, a 6 mm extension and 0.7 mm nominal clearance per side. The free body weighs 10 g. The socket shifts from (100, 130) mm to (102, 128) mm. Both trials use the same learned pickup and shifted fixture. The control targets the old coordinate. The candidate uses a measured marker and the registered waypoint policy.
- The simulator checks contact and joint envelopes every millisecond. Success requires maintained grip in transport, at least 24 mm lift, a settled release with floor contact, at least 5.1 mm depth, at least 0.1 mm lateral clearance, at most 0.5 mm axis error and no unexpected contact. The contact proxy cannot establish absence of physical damage or electrical continuity.

The candidate is eligible only after all checks pass, including the expected stopped control. The local version pointer checks the canonical JSON digest before an atomic swap. A rollback drill reselects the prior revision, re-evaluates the 128 legacy labels and restores the candidate. A failed transfer gate leaves the prior simulation revision in place. This mechanism assumes a trusted local directory. It grants no physical release authority.

## Interpreting the counters

One kit contributes three attempts, including one miss and its assisted retry. Two operations are verified. One of two required operations succeeds first pass. Only the insertion counts as autonomous at the operation level, yielding one autonomous completion per three attempts. The kit as a whole required intervention. The other two retry trials, the deliberately misaligned control and the negative inspections are excluded from operational economics.

The run uses simulated motion time plus an illustrative 60 seconds of review. Assumptions are 32 W active, 6 W idle, $0.18/kWh, $9 per elapsed machine hour, $32 per review hour and $1.50 per verified step. None are metered costs or realized returns.

This is a small, controlled test of transfer within a known work envelope. The same generated scene parameters drive separate sensor and physics fixtures. It does not establish field reliability, arbitrary part recognition, live kinesthetic teaching, continuous recovery under load, flexible cable routing or general manipulation. Physical qualification would require representative recorded trials, calibrated instruments, measured force and electrical acceptance criteria, engineered safeguards and a separately authorized commissioning process.
