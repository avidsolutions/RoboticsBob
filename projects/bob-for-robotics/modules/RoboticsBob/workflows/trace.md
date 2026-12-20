# Find a missing frame link or timing gap at the instant of a sensor reading

**Navigation developer** · [Skill](../.bob/skills/roboticsbob-trace/SKILL.md) · [Command](../.bob/commands/roboticsbob-trace.md)

> Nav2 dropped this simulated laser scan. Can we trace it to map at its first-ray timestamp?

## Prepare

Sensor and ancestor frame IDs, first-ray stamp and two TFMessage exports for dynamic and static transforms. For a supplied example, use that file alone. For a new export, consult the [field guide](../GUIDE.md) and [example schema](../examples/trace.json).

## Run and interpret

```sh
python3 -B partner.py trace examples/trace.json
python3 -B partner.py trace examples/trace-hold.json
```

1. Confirm both TF streams and the sensor use one clock epoch. Keep namespaces intact and preserve arrival order per edge.
2. Trace child to parent until the ancestor. Compare the request with each dynamic edge's earliest and latest observed stamp.
3. Identify the first unresolved edge and separate timing gaps from topology errors. Send the bounded result to a reviewer for a simulator lookup.

## Accept or recover

Use only the requested input. Run the second example separately if requested. Read the actual status and fields, even when a filename suggests an outcome. Hold on a broken chain, cycle, conflicting definitions, non-increasing history or out-of-window timestamp. No physical actuation. Obtain one clock epoch with distinct static and dynamic sources. Repeat at the original sensor stamp.

Return a sensor-to-ancestor path, dynamic time windows in nanoseconds and specific blocking issues. Use the [handoff](../templates/handoff.md) and identify what still requires Simulation lead or independent robotics engineer. Follow [replay instructions](../OPERATING.md) after material changes.
