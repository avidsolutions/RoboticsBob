---
name: roboticsbob-match
description: "Diagnose why a simulated lidar topic has a silent subscriber. One publisher and one subscriber with resolved topic, type, reliability and durability from the same simulation"
---

# Diagnose why a simulated lidar topic has a silent subscriber

Use for ROS 2 integration engineer. Required evidence includes One publisher and one subscriber with resolved topic, type, reliability and durability from the same simulation. Read the [workflow](../../../workflows/match.md). Use the corresponding [input guide](../../../GUIDE.md) section for a new export.

1. Confirm a single topic pair, ROS distribution, namespace and simulation session. Use resolved remappings.
2. Compare the offered and requested profiles in that order. Record the verdict for each policy and both names and types.
3. Explain whether historical samples are eligible under these policies. Ask the owner to verify other QoS settings and actual message delivery.

Use only the named input when supplied. Verify it with the approved local `roboticsbob_match` MCP tool or the matching documented CLI invocation. For the first demonstration only, run `python3 -B partner.py match examples/match.json`. Return an endpoint comparison with policy verdicts and historical sample eligibility. Keep the original input and source version. Hold on unresolved profiles or any name, type or policy mismatch. Never change endpoint settings. Recover the effective policies and remapped names from the original simulator. Recheck the same pair. Request human review by the designated reviewer.
