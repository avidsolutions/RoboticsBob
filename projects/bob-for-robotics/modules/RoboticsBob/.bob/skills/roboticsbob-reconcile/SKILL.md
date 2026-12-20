---
name: roboticsbob-reconcile
description: "Check whether a lidar handoff describes one capture. Raw match, inspect and trace inputs, a capture alias for each export and the recorded scan topic"
---

# Check whether a lidar handoff describes one capture

Use for Simulation lead. Required evidence includes Raw match, inspect and trace inputs, a capture alias for each export and the recorded scan topic. Read the [workflow](../../../workflows/reconcile.md). Use the corresponding [input guide](../../../GUIDE.md) section for a new export.

1. Recover recording metadata and the original clock epoch for each export. Keep its capture alias independent of the others.
2. Rerun match, inspect and trace. Review every held subreport before combining the evidence.
3. Compare the recording aliases, resolved topic, LaserScan type, sensor frame and first-ray stamp. Give the reviewer any discrepancies with the original exports.

Use only the named input when supplied. Verify it with the approved local `roboticsbob_reconcile` MCP tool or the matching documented CLI invocation. For the first demonstration only, run `python3 -B partner.py reconcile examples/reconcile.json`. Return a combined capture report with three component decisions and discrepancies across exports. Keep the original input and source version. Hold on a failed subcheck or conflicting capture, topic, type, frame or time. Never relabel independent recordings to force agreement. Recover all three inputs from the same session. Preserve the earlier report and rerun with the corrected evidence. Request human review by the designated reviewer.
