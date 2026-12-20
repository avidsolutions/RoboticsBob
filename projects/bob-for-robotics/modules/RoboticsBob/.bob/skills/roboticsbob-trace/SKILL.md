---
name: roboticsbob-trace
description: "Find a missing frame link or timing gap at the instant of a sensor reading. Sensor and ancestor frame IDs, first-ray stamp and two TFMessage exports for dynamic and static transforms"
---

# Find a missing frame link or timing gap at the instant of a sensor reading

Use for Navigation developer. Required evidence includes Sensor and ancestor frame IDs, first-ray stamp and two TFMessage exports for dynamic and static transforms. Read the [workflow](../../../workflows/trace.md). Use the corresponding [input guide](../../../GUIDE.md) section for a new export.

1. Confirm both TF streams and the sensor use one clock epoch. Keep namespaces intact and preserve arrival order per edge.
2. Trace child to parent until the ancestor. Compare the request with each dynamic edge's earliest and latest observed stamp.
3. Identify the first unresolved edge and separate timing gaps from topology errors. Send the bounded result to a reviewer for a simulator lookup.

Use only the named input when supplied. Verify it with the approved local `roboticsbob_trace` MCP tool or the matching documented CLI invocation. For the first demonstration only, run `python3 -B partner.py trace examples/trace.json`. Return a sensor-to-ancestor path, dynamic time windows in nanoseconds and specific blocking issues. Keep the original input and source version. Hold on a broken chain, cycle, conflicting definitions, non-increasing history or out-of-window timestamp. No physical actuation. Obtain one clock epoch with distinct static and dynamic sources. Repeat at the original sensor stamp. Request human review by the designated reviewer.
