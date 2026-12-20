---
name: robotics-lifecycle
description: Plan, run or resume a PicoSCARA engineering project using the bounded local simulation pipeline.
---

# Digital arm workflow

1. Read AGENTS.md and docs/quickstart.md. Start with the user's requested outcome. For a concept use the read-only roboticsbob_design tool if configured. Otherwise use the validated local plan operation. State every assumed dimension and the capability boundary.
2. Request local execution through the trusted fixed runner only for a requested build. Use an argument vector and a fresh private directory external to the package. Never make a shell program out of a prompt, command argument, path, model or file. If only a terminal string is available, use a fixed demonstration command for an explicit demo or show the human the validated plan. Do not execute arbitrary input.
3. Read state.json, the latest events and relevant stage reports. Delegate CAD review to robotics-design, monitoring to robotics-operations, and model evaluation to robotics-policy. Never substitute existing example results for actual executions. Recover only a clean unchanged revision. Create a separate project for changes.
4. For a custom simulation, show the bundle digest and the acceptance evidence. Obtain explicit user direction to simulate that revision before using run-sim. The reference demo is a single offline test. A digest is not independent authorization.
5. Report errors and design limits including stiffness, clearance, contact assumptions and status of human review. Never execute firmware payloads, open ports, trigger fabrication, change hardware or authorize field use.
