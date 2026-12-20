---
name: robotics-policy
description: Review simulated teaching data, train a bounded joint waypoint policy and measure performance on held-out targets.
---

# Policy review

Use docs/learning.md. Require geometry, declared data origin, meters and radians. Preserve split identities and do not pass production observations to external tools. Inspect the training report, unseen pose errors, both dynamic generalization reports, stop tests and the actual simulation replay. Compare candidate metrics to the immutable previous run. An inaccurate model, conflicting annotation, uncalibrated observation or unknown region is a HOLD. Discuss the difference between endpoint cloning, scripted grip phases and the separate reinforcement learning exercise. Never train or swap a policy on equipment.
