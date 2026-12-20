# Practice, review and recovery

### /roboticsbob-match

- **Try** — My simulated scan subscriber is silent. Does this publisher meet its QoS requests?
- **Check** — Review examples/match.json independently. Test the offered versus requested profile direction. Trace the first-ray time through the actual frame chain. Reject mixed capture aliases. For a posture, match joint names and units and distinguish bounds from collision checking. Name the observation that would change the result.
- **Recover** — Inspect examples/match-hold.json. Identify the blocking evidence. Recover the effective policies and remapped names from the original simulator. Recheck the same pair.

### /roboticsbob-inspect

- **Try** — How many beams in this simulated scan survive the sensor limits and our 75 percent threshold?
- **Check** — Review examples/inspect.json independently. Test the offered versus requested profile direction. Trace the first-ray time through the actual frame chain. Reject mixed capture aliases. For a posture, match joint names and units and distinguish bounds from collision checking. Name the observation that would change the result.
- **Recover** — Inspect examples/inspect-hold.json. Identify the blocking evidence. Check the sensor export against its range limits and inclusive angle convention. Recheck with an independently captured sample.

### /roboticsbob-trace

- **Try** — Nav2 dropped this simulated laser scan. Can we trace it to map at its first-ray timestamp?
- **Check** — Review examples/trace.json independently. Test the offered versus requested profile direction. Trace the first-ray time through the actual frame chain. Reject mixed capture aliases. For a posture, match joint names and units and distinguish bounds from collision checking. Name the observation that would change the result.
- **Recover** — Inspect examples/trace-hold.json. Identify the blocking evidence. Obtain one clock epoch with distinct static and dynamic sources. Repeat at the original sensor stamp.

### /roboticsbob-reconcile

- **Try** — Our lidar checks passed separately. Can the team reproduce them from the same simulation run?
- **Check** — Review examples/reconcile.json independently. Test the offered versus requested profile direction. Trace the first-ray time through the actual frame chain. Reject mixed capture aliases. For a posture, match joint names and units and distinguish bounds from collision checking. Name the observation that would change the result.
- **Recover** — Inspect examples/reconcile-hold.json. Identify the blocking evidence. Recover all three inputs from the same session. Preserve the earlier report and rerun with the corrected evidence.

### /roboticsbob-compare

- **Try** — Does this simulated gripper posture fit the joint limits of our tabletop arm model?
- **Check** — Review examples/compare.json independently. Test the offered versus requested profile direction. Trace the first-ray time through the actual frame chain. Reject mixed capture aliases. For a posture, match joint names and units and distinguish bounds from collision checking. Name the observation that would change the result.
- **Recover** — Inspect examples/compare-hold.json. Identify the blocking evidence. Verify the pinned model, export namespace and units. Obtain a complete simulated sample and rerun the comparison.
