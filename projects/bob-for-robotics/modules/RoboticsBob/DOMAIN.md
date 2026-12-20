# RoboticsBob scope review

ROS developers, integration engineers and simulation leads should agree on the intended decision and data class with Simulation lead or independent robotics engineer.

Use de-identified simulation exports. Preserve the clock, capture, frame, units and model revision. Never send device commands, change firmware, start a controller or infer physical safety from an offline check.

Test the offered versus requested profile direction. Trace the first-ray time through the actual frame chain. Reject mixed capture aliases. For a posture, match joint names and units and distinguish bounds from collision checking.

Check the applicable RoboticsBob rows in [the screening matrix](COMPLIANCE.md) and verify the sources in [user research](RESEARCH.md). For the sector review, record the jurisdiction, decision owner, permitted source, review date and unresolved actions in compliance.md. The release owner must resolve those actions before any supervised pilot.
