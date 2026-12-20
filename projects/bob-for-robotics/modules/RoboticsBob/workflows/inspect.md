# Measure usable lidar returns before interpreting a recorded scan

**Perception engineer** · [Skill](../.bob/skills/roboticsbob-inspect/SKILL.md) · [Command](../.bob/commands/roboticsbob-inspect.md)

> How many beams in this simulated scan survive the sensor limits and our 75 percent threshold?

## Prepare

One LaserScan JSON export, expected frame and project-defined minimum usable fraction. For a supplied example, use that file alone. For a new export, consult the [field guide](../GUIDE.md) and [example schema](../examples/inspect.json).

## Run and interpret

```sh
python3 -B partner.py inspect examples/inspect.json
python3 -B partner.py inspect examples/inspect-hold.json
```

1. Recover the agreed threshold and frame from the experiment plan. Preserve units, beam positions and missing values.
2. Compare ray count with angular coverage. Report missing, outside-bound and usable rays separately.
3. Retain the first-ray timestamp with its frame. Use these for trace only if both exports share a clock and recording.

## Accept or recover

Use only the requested input. Run the second example separately if requested. Read the actual status and fields, even when a filename suggests an outcome. Hold for a frame or array mismatch, empty scan or insufficient usable fraction. Never infer a clear path from absent returns. Check the sensor export against its range limits and inclusive angle convention. Recheck with an independently captured sample.

Return a scan quality report with counts, range extrema in meters, frame and first-ray timestamp. Use the [handoff](../templates/handoff.md) and identify what still requires Simulation lead or independent robotics engineer. Follow [replay instructions](../OPERATING.md) after material changes.
