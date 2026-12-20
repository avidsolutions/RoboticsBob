# Diagnose why a simulated lidar topic has a silent subscriber

**ROS 2 integration engineer** · [Skill](../.bob/skills/roboticsbob-match/SKILL.md) · [Command](../.bob/commands/roboticsbob-match.md)

> My simulated scan subscriber is silent. Does this publisher meet its QoS requests?

## Prepare

One publisher and one subscriber with resolved topic, type, reliability and durability from the same simulation. For a supplied example, use that file alone. For a new export, consult the [field guide](../GUIDE.md) and [example schema](../examples/match.json).

## Run and interpret

```sh
python3 -B partner.py match examples/match.json
python3 -B partner.py match examples/match-hold.json
```

1. Confirm a single topic pair, ROS distribution, namespace and simulation session. Use resolved remappings.
2. Compare the offered and requested profiles in that order. Record the verdict for each policy and both names and types.
3. Explain whether historical samples are eligible under these policies. Ask the owner to verify other QoS settings and actual message delivery.

## Accept or recover

Use only the requested input. Run the second example separately if requested. Read the actual status and fields, even when a filename suggests an outcome. Hold on unresolved profiles or any name, type or policy mismatch. Never change endpoint settings. Recover the effective policies and remapped names from the original simulator. Recheck the same pair.

Return an endpoint comparison with policy verdicts and historical sample eligibility. Use the [handoff](../templates/handoff.md) and identify what still requires Simulation lead or independent robotics engineer. Follow [replay instructions](../OPERATING.md) after material changes.
