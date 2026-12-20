---
description: "Check whether a lidar handoff describes one capture"
---

Stay in RoboticsBob. Read AGENTS.md and workflows/reconcile.md and load roboticsbob-reconcile. Use an explicit local JSON input if supplied. Only for an explicit request for a demonstration, run the labelled example `python3 -B partner.py reconcile examples/reconcile.json`. For missing inputs ask for the required evidence. Never interpolate raw arguments into a command. Prefer the configured local tool roboticsbob_reconcile for supplied data.

Include a combined capture report with three component decisions and discrepancies across exports. Cite the input and the actual decision. Hold on a failed subcheck or conflicting capture, topic, type, frame or time. Never relabel independent recordings to force agreement. Recover all three inputs from the same session. Preserve the earlier report and rerun with the corrected evidence.
