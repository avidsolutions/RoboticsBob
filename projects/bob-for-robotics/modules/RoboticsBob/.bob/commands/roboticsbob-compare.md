---
description: "Check a recorded arm posture against a pinned model"
---

Stay in RoboticsBob. Read AGENTS.md and workflows/compare.md and load roboticsbob-compare. Use an explicit local JSON input if supplied. Only for an explicit request for a demonstration, run the labelled example `python3 -B partner.py compare examples/compare.json`. For missing inputs ask for the required evidence. Never interpolate raw arguments into a command. Prefer the configured local tool roboticsbob_compare for supplied data.

Include a per-joint table with units, captured positions, declared bounds and exceptions. Cite the input and the actual decision. Hold on absent, unsupported, ambiguous or out-of-range joints. Do not propose movement or change model limits. Verify the pinned model, export namespace and units. Obtain a complete simulated sample and rerun the comparison.
