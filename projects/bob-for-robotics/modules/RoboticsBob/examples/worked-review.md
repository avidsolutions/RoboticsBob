# Worked review for ROS 2 integration engineer

The synthetic question was “My simulated scan subscriber is silent. Does this publisher meet its QoS requests?” I used [match.json](match.json) with `python3 -B partner.py match examples/match.json`. The expected decision is REVIEW. The reliable publisher meets the best-effort subscriber request. The supplied LaserScan endpoints match on /sim/scan.

I challenged this with [the second case](match-hold.json). The expected decision is HOLD. Hold on unresolved profiles or any name, type or policy mismatch. Never change endpoint settings. Recover the effective policies and remapped names from the original simulator. Recheck the same pair.

**Reviewer** — Simulation lead or independent robotics engineer. Test the offered versus requested profile direction. Trace the first-ray time through the actual frame chain. Reject mixed capture aliases. For a posture, match joint names and units and distinguish bounds from collision checking. Neither run establishes an external effect.
