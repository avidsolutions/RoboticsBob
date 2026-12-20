# Check a recorded arm posture against a pinned model

**Robotics lab instructor** · [Skill](../.bob/skills/roboticsbob-compare/SKILL.md) · [Command](../.bob/commands/roboticsbob-compare.md)

> Does this simulated gripper posture fit the joint limits of our tabletop arm model?

## Prepare

RoboticsBob model metadata with movable joint limits and one simulated JointState export including positions. For a supplied example, use that file alone. For a new export, consult the [field guide](../GUIDE.md) and [example schema](../examples/compare.json).

## Run and interpret

```sh
python3 -B partner.py compare examples/compare.json
python3 -B partner.py compare examples/compare-hold.json
```

1. Confirm the exported model and simulation describe the same arm revision. Preserve the original names, timestamps and units.
2. Match joints by name and inspect inclusive position bounds in radians for revolute joints and meters for prismatic joints.
3. Flag unknown joints and report each comparison. Separate the sample check from trajectory, collision and hardware review.

## Accept or recover

Use only the requested input. Run the second example separately if requested. Read the actual status and fields, even when a filename suggests an outcome. Hold on absent, unsupported, ambiguous or out-of-range joints. Do not propose movement or change model limits. Verify the pinned model, export namespace and units. Obtain a complete simulated sample and rerun the comparison.

Return a per-joint table with units, captured positions, declared bounds and exceptions. Use the [handoff](../templates/handoff.md) and identify what still requires Simulation lead or independent robotics engineer. Follow [replay instructions](../OPERATING.md) after material changes.
