# Architecture and evidence flow

RoboticsBob is a single-user, local engineering workbench. IBM Bob provides the primary interaction through the RoboticsBob mode, project skills and slash commands. The Python application owns validation, workflow state and tool execution. Native adapters own geometry, physics, firmware checks and learning. No device-control plane exists inside the language model or the Python runner.

```mermaid
flowchart LR
  B[IBM Bob] --> P[Read-only MCP planner]
  B -->|reviewed local command| W[Workflow runner]
  C[Local CLI] --> W
  P --> S[Bounded specification]
  W --> S
  S --> M[CAD, load screen, BOM]
  M --> D[URDF and MuJoCo]
  D --> E[Monitor, wiring, mock ROS]
  D --> V[RGB-D fixture]
  V --> L[BC training and ONNX parity]
  E --> Q[Rollouts and injected faults]
  L --> Q
  Q --> A[Simulation bundle]
  A -->|revision checkpoint| T[Measured operation]
  T --> R[Diagnostics and evidence]
  R -->|explicit new revision| S
  H[Site gateway] -->|signed offline capture only| X[Independent review]
  R --> X
```

The specification compiler and staged builder share the same parsing and validation code. A concept-only route cannot be executed. `workflow.STAGES` names prerequisites, ownership and the fixed sequence. A failed stage never marks a downstream result ready. A hash chain binds each committed file set to the previous state. Only a complete verified simulation can be used as an iteration baseline. A new build regenerates all stages. The original project is never silently replaced.

## Reference lifecycle

| Requested step | Implementation and evidence | Boundary |
|---|---|---|
| 1–2. Describe and specify | requirements.py produces a typed spec, schema, assumptions, trade-offs, power allocation and acceptance targets | Limited English grammar and one executable architecture |
| 3–5. Design, model, cost | mechanical.py and cad_sheets.py export STEP, STL, SCAD, dimensions, load cases and a costed bill | Component envelopes and first-order calculations |
| 6–7. Wire and program | controls.py generates a passive board, harness, monitor firmware, host harness and mock controller project | No motor output. Native ROS runtime unobserved |
| 8–9. Simulate and check | sim_model.py and sim.py run a contact grasp and verify joint, actuator, velocity and collision conditions. sim_drake.py adds an independent kinematic check | Rigid-body simulation |
| 10–11. Prepare construction | Drawings, individual meshes, assembly traveler and cad_inventory.py | No machine output, purchasing or fabricated parts |
| 12. Calibrate | hardware.py fits and checks a three-point sensor profile. vision.py solves a synthetic camera mapping | Real gauges, assembly and calibration pending |
| 13–14. Teach and train | teach.py, episodes.py, learning.py and portable.py convert labels, fit, validate and export models | Analytic teacher in delivered project |
| 15. Stage and deploy | Candidate combines versioned data, approved local engine identity, models, control configuration and geometry | Local simulation only, no human approval asserted |
| 16. Pick and place | New MuJoCo process state uses learned targets and validated dynamics after a simulation checkpoint | Fixed reference demo is automated. No physical behavior |
| 17–18. Monitor and diagnose | monitor.py calls the existing compare workflow for every observed sample. The C++ monitor processes the synthetic ADC stream. Four failure replays preserve reasons | No live telemetry or site HIL |
| 19–20. Improve and revalidate | Analysis reports residuals and follow-up work. Explicit iterate compares the previous run, retrains and repeats validation | No closed-loop updates to deployed equipment |

## Scope of the 28 disciplines

| Domain group | Current coverage |
|---|---|
| 1–3. Architecture, mechanical, CAD and manufacturing | SCARA requirements and engineering outputs, validated digital solids and interface constraints |
| 4–6. Electronics, embedded and ROS | Passive monitoring hardware, firmware and mock workspace. Controller integration remains unverified |
| 7–10. Simulation, dynamics, planning and grasping | Two-link IK, FK, quintic motion, measured contact grasp, recovery tests and cross-engine checks |
| 11–13. Navigation, humanoid and legged | Separate mobile grid exercise. Humanoid, quadruped, vehicle and aerial requests stop at concept or existing guidance |
| 14–16. Vision, mapping and fusion | Planar color and depth, point sampling and sensor consistency. Separate 2D mapping and position fusion. General SLAM absent |
| 17–20. Learning, RL, imitation and VLA | Joint imitation, ONNX and isolated PPO. Vision-language policies and foundation model execution absent |
| 21–24. Twins, diagnostics, safety and hardware | Virtual arm, synthetic signal loopback, role checks, signed observation interface. Physical twin alignment and acceptance blocked |
| 25–28. Deployment, coordination, experiments and orchestration | Local immutable candidates, two-agent reservation fixture, trial ledger and resumable stage execution |

The original 18 skills are preserved. Three additions separate lifecycle builds, policy evaluation and evidence review. The seven original commands are joined by plan, demo, build, policy and verify. The baseline mode remains single. The eight-tool optional MCP bridge is read-only. The five-tool legacy lab remains independently testable.

## Integration boundary

The [76-entry audit](../integrations/audit.csv) records the declared baseline, actual code, evidence and limitation of each entry. It distinguishes a procedure, an adapter proven on a fixture and an executed local tool. None of the entries carries physical acceptance. The new Arduino, Drake, data and RL checks extend that catalog separately. A provider's public documentation or the ability to retrieve a source file is insufficient to establish an operational connection.

IBM documents [watsonx Orchestrate agentic workflows](https://developer.watson-orchestrate.ibm.com/tools/flows/overview) with branching, asynchronous work and human participation. A suitable future role is routing a redacted revision and review request to independent reviewers. This release has no configured tenant, cloud action, credential exchange, orchestration deployment or callback. Keep project integrity checks and physical safeguards independent of any workflow service.
