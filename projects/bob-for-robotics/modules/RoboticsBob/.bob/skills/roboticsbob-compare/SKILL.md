---
name: roboticsbob-compare
description: "Check a recorded arm posture against a pinned model. RoboticsBob model metadata with movable joint limits and one simulated JointState export including positions"
---

# Check a recorded arm posture against a pinned model

Use for Robotics lab instructor. Required evidence includes RoboticsBob model metadata with movable joint limits and one simulated JointState export including positions. Read the [workflow](../../../workflows/compare.md). Use the corresponding [input guide](../../../GUIDE.md) section for a new export.

1. Confirm the exported model and simulation describe the same arm revision. Preserve the original names, timestamps and units.
2. Match joints by name and inspect inclusive position bounds in radians for revolute joints and meters for prismatic joints.
3. Flag unknown joints and report each comparison. Separate the sample check from trajectory, collision and hardware review.

Use only the named input when supplied. Verify it with the approved local `roboticsbob_compare` MCP tool or the matching documented CLI invocation. For the first demonstration only, run `python3 -B partner.py compare examples/compare.json`. Return a per-joint table with units, captured positions, declared bounds and exceptions. Keep the original input and source version. Hold on absent, unsupported, ambiguous or out-of-range joints. Do not propose movement or change model limits. Verify the pinned model, export namespace and units. Obtain a complete simulated sample and rerun the comparison. Request human review by the designated reviewer.
