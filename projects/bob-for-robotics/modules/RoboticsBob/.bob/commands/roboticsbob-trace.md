---
description: "Find a missing frame link or timing gap at the instant of a sensor reading"
---

Stay in RoboticsBob. Read AGENTS.md and workflows/trace.md and load roboticsbob-trace. Use an explicit local JSON input if supplied. Only for an explicit request for a demonstration, run the labelled example `python3 -B partner.py trace examples/trace.json`. For missing inputs ask for the required evidence. Never interpolate raw arguments into a command. Prefer the configured local tool roboticsbob_trace for supplied data.

Include a sensor-to-ancestor path, dynamic time windows in nanoseconds and specific blocking issues. Cite the input and the actual decision. Hold on a broken chain, cycle, conflicting definitions, non-increasing history or out-of-window timestamp. No physical actuation. Obtain one clock epoch with distinct static and dynamic sources. Repeat at the original sensor stamp.
