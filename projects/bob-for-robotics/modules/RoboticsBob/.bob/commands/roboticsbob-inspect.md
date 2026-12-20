---
description: "Measure usable lidar returns before interpreting a recorded scan"
---

Stay in RoboticsBob. Read AGENTS.md and workflows/inspect.md and load roboticsbob-inspect. Use an explicit local JSON input if supplied. Only for an explicit request for a demonstration, run the labelled example `python3 -B partner.py inspect examples/inspect.json`. For missing inputs ask for the required evidence. Never interpolate raw arguments into a command. Prefer the configured local tool roboticsbob_inspect for supplied data.

Include a scan quality report with counts, range extrema in meters, frame and first-ray timestamp. Cite the input and the actual decision. Hold for a frame or array mismatch, empty scan or insufficient usable fraction. Never infer a clear path from absent returns. Check the sensor export against its range limits and inclusive angle convention. Recheck with an independently captured sample.
