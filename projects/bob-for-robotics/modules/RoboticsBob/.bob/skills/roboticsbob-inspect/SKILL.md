---
name: roboticsbob-inspect
description: "Measure usable lidar returns before interpreting a recorded scan. One LaserScan JSON export, expected frame and project-defined minimum usable fraction"
---

# Measure usable lidar returns before interpreting a recorded scan

Use for Perception engineer. Required evidence includes One LaserScan JSON export, expected frame and project-defined minimum usable fraction. Read the [workflow](../../../workflows/inspect.md). Use the corresponding [input guide](../../../GUIDE.md) section for a new export.

1. Recover the agreed threshold and frame from the experiment plan. Preserve units, beam positions and missing values.
2. Compare ray count with angular coverage. Report missing, outside-bound and usable rays separately.
3. Retain the first-ray timestamp with its frame. Use these for trace only if both exports share a clock and recording.

Use only the named input when supplied. Verify it with the approved local `roboticsbob_inspect` MCP tool or the matching documented CLI invocation. For the first demonstration only, run `python3 -B partner.py inspect examples/inspect.json`. Return a scan quality report with counts, range extrema in meters, frame and first-ray timestamp. Keep the original input and source version. Hold for a frame or array mismatch, empty scan or insufficient usable fraction. Never infer a clear path from absent returns. Check the sensor export against its range limits and inclusive angle convention. Recheck with an independently captured sample. Request human review by the designated reviewer.
