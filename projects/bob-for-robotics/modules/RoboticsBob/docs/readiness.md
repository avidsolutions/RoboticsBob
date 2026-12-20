# Release readiness · RoboticsBob 3.0.0-alpha.1

**20 December 2026. Local engineering preview. Production HOLD.** This release demonstrates a bounded, offline digital arm lifecycle and a separate mobile navigation fixture. No physical build or live IBM Bob completion is claimed.

## Baseline rechecked

The source was the original personal-partners-v2.0.1 RoboticsBob archive with SHA-256 `26af34e9bc7a25906e2b679b77702be639b8f6a39a907b4b5f4c8c2796f823ab`. All 94 listed files matched the inventory. The package had 18 project skills, seven commands, 76 catalog entries, three declared direct probes, 73 declared guides and five diagnostic workflows. A fresh run passed 33 core, 12 native and five interface tests plus 15 separately executed checks. The negative posture example held the slide at 41 mm against 40 mm. All 18 paired model cases remained unobserved.

The source review covered the native package, partner overlays, shared generation path, command and skill surfaces, provider code, permissions, journals, tests, trial material, and the [integration catalog](../integrations/audit.csv). The old package's three probes had different scopes. A local CAD coupon ran, while the two API probes had mocked response checks. A guided entry by itself delivered no SDK or hardware verification. No prior production or physical approval was carried forward.

## Digital evidence

| Check | Expected | Observed |
|---|---|---|
| Core and platform tests | No skips or failures | 138 passed, including 50 original and 88 new tests |
| Additional legacy checks | Three per workflow | 15 passed |
| Mechanical design | Valid model exchange and bounded parts | 11 assembly solids, five distinct part geometries, two modeled pose checks, STEP, STL and GLB exchange |
| Firmware | Host diagnostic faults identified, AVR image built | Expected fault frames 4 and 5, identical 3,842-byte monitor images across two builds |
| Training | Two held-out regions within 0.5 mm | 320 teacher labels, 128 separate poses, maximum forward error 0.00521 mm. Both ONNX heads within 1e-10 rad |
| Nominal learned rollout | At least 24 mm lift, at most 3 mm goal error, no unexpected contacts | 31.94 mm lift, 0.0138 mm error, zero unexpected contacts, 550 samples checked |
| Alternate geometry | Rerun all checks and remain within regression budgets | 115/95 mm links, 8 g, 0.0161 mm goal error, 548 samples |
| Fault injection | Fail safely in simulation with a specific reason | Stop, stale encoder, jam and obstacle each stopped as expected |
| Sensitivity sweep | Four geometry/load cases, five pickup offsets each | 20 passed, maximum placement error 0.505 mm rounded upward |
| Independent kinematics | Valid rollouts accepted and altered cases rejected | Nine Drake checks passed. This covers kinematics, not a second grasp dynamics trial |
| Mobile and RL exercises | Coordinated collision-free paths and discrete centering | Two-agent conflict resolved in 15 ticks. All six PPO evaluation starts centered |

The counts cover separate, sometimes overlapping checks. They are not a single success rate. Fixture outputs are model-specific simulations. The 0.0138 mm figure is a numerical residual in that world, not a physical tolerance or accuracy prediction.

## Release gates

| Category | Evidence and decision |
|---|---|
| Implemented and executable | Bounded intent, local orchestration, versioned evidence, parametric CAD, offline model fitting, diagnostics, replay and simulation staging |
| Implemented but not integrated at a live site | Credentialed metadata probes, file-based gateway verifier, optional editor adapters, mock ROS assets and offline sign-off checks |
| Simulation only | Pickup, motion constraints, synthetic vision, virtual ADC, recovery cases, separate navigation and RL labs |
| Guided external workflows | See the per-row audit. Commercial CAD editing, Gazebo, MoveIt, Isaac, general sensor SDKs and robot-specific controllers remain unvalidated |
| Partial implementation | Procurement constraints and assembly traveler, passive electronics, simulated calibration, restricted dataset adapters, local review and regression gating |
| Missing or unverified | Live Bob trials, qualified hardware bill, physical arm and actuating firmware, machine operation, real calibration, closed-loop control, hardware-in-the-loop, general SLAM, VLA/foundation-model execution, physical model transfer and operational acceptance |

## What prevents a physical release

1. The effective link-stiffness assumption is unverified. A 1.8 GPa proxy deflects 3.594 mm against 2 mm of nominal stand-off. The 10 GPa design target yields a 0.647 mm proxy and excludes joint compliance. Ordinary fit prints cannot be assumed suitable for powered use. Select actual compatible components and verify measured deflection, tolerances, load retention and clearance. The $1,032.55 planning allowance excludes the safety cell, host and labor.
2. Device-name discovery returned zero candidate USB serial ports. No port was opened. Real sensor, controller, board, power and device identity evidence is absent. The monitor firmware has no motor output. Independent safeguarding, witnessed commissioning, operator authority, physical acceptance and site-managed deployment remain blocked. See [acceptance](../rb/controls_assets/ACCEPTANCE.md).
3. ROS 2 runtime, KiCad DRC, OpenSCAD and FreeCAD native execution were unavailable. No supported plugin or command in this release should be treated as live evidence for those systems. The Blender Python path ran separately.
4. Local Bob Shell 1.0.6 listed RoboticsBob. No authenticated, skill-capable paired model test was possible. No BOB_API_KEY was present for [headless Bob](https://bob.ibm.com/docs/shell/getting-started/start-bobshell-non-interactive), and no approved pair of independently pinned deployments was supplied. All 18 cases are planned and unscored. Follow [the original protocol](../TRIALS.md) using isolated profiles and independent observers. Mode discovery, offline MCP results and client tests do not satisfy this gate.

**Disposition** — evaluate locally with the supplied examples. Keep pilot, fabrication, hardware, autonomous operation and production decisions on hold.
