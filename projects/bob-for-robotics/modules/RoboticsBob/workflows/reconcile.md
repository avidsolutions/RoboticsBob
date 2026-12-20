# Check whether a lidar handoff describes one capture

**Simulation lead** · [Skill](../.bob/skills/roboticsbob-reconcile/SKILL.md) · [Command](../.bob/commands/roboticsbob-reconcile.md)

> Our lidar checks passed separately. Can the team reproduce them from the same simulation run?

## Prepare

Raw match, inspect and trace inputs, a capture alias for each export and the recorded scan topic. For a supplied example, use that file alone. For a new export, consult the [field guide](../GUIDE.md) and [example schema](../examples/reconcile.json).

## Run and interpret

```sh
python3 -B partner.py reconcile examples/reconcile.json
python3 -B partner.py reconcile examples/reconcile-hold.json
```

1. Recover recording metadata and the original clock epoch for each export. Keep its capture alias independent of the others.
2. Rerun match, inspect and trace. Review every held subreport before combining the evidence.
3. Compare the recording aliases, resolved topic, LaserScan type, sensor frame and first-ray stamp. Give the reviewer any discrepancies with the original exports.

## Accept or recover

Use only the requested input. Run the second example separately if requested. Read the actual status and fields, even when a filename suggests an outcome. Hold on a failed subcheck or conflicting capture, topic, type, frame or time. Never relabel independent recordings to force agreement. Recover all three inputs from the same session. Preserve the earlier report and rerun with the corrected evidence.

Return a combined capture report with three component decisions and discrepancies across exports. Use the [handoff](../templates/handoff.md) and identify what still requires Simulation lead or independent robotics engineer. Follow [replay instructions](../OPERATING.md) after material changes.
