# PicoSCARA physical acceptance record

**BLOCKED.** This blank record and all simulation, firmware and harness outputs are engineering inputs. A qualified site team owns the risk assessment, integration, protective measures, test procedures, validation and authorization. The available firmware observes four positions. It has no motor, enable, brake or reset output. RoboticsBob does not approve hardware operation.

## Configuration to freeze

Record robot and cell asset IDs, drawings, PCB revision, verified bill of materials, tolerances, as-built masses, payload and tool, part and drive ratings, controller revisions, gateway identity, monitor image and configuration digests, calibration, model revision, test instruments, operator, independent reviewer and review date. Qualify the site-specific circuit and software independently. Any relevant change invalidates earlier acceptance.

## Evidence gates for the qualified test team

| Item | Required independent evidence | Outcome |
| --- | --- | --- |
| Engineering review | Part and interface fit, fastener retention, load and thermal margins, measured drive currents including brake, wire protection, signal conditioning, sensor error budget and hazard analysis | BLOCKED |
| Energy isolation | Approved isolation procedure, secure fixture and load restraint, brake and anti-drop design, verified absence of hazardous stored energy before work | BLOCKED |
| Safeguards | Assessed hazards, validated emergency stop and reset behavior, independent interlocks, travel and speed limits, prevention of unexpected restart, worst-case stopping data and stop distance | BLOCKED |
| Harness | De-energized pin-by-pin checks against approved schematic, independent check for shorts between domains, correct keyed mating, continuity, passive monitor isolation and contact truth table | BLOCKED |
| Calibration | Independent gauge measurements, frame directions, joint zero, limits, repeatability, time alignment and calibrated tool center point | BLOCKED |
| HIL | Isolated test stand with no actuators. Test loss of power, disconnect, bad check, wrong node or firmware, stale telemetry, high speed and stuck readings. Test recovery with manual reset. | BLOCKED |
| Authorization | Independent safety sign-off, named operator and supervisor, bounded task and approved version, controlled rollback plan, permissions and time window | BLOCKED |
| Physical operation | Site-managed guarded commissioning under approved procedures, unloaded and rated task evidence, independent review of failures and retained trace | BLOCKED |

Record expected and actual outcomes, signed evidence identifiers, deviations and owner for each row. Hold any failed, missing, expired or conflicting row. A site-specific procedure must govern recovery. Never bypass the site safety path or rely on the telemetry mirror for a protective action.

## Monitor calibration worksheet

A qualified technician uses an independently measured fixture under the site's isolation and restraint procedure. Measure the transducer at each reference position without relying on commanded motion or mechanical hard stops. Use increasing polarity. Repeat in both directions to measure backlash and hysteresis. Record raw 10-bit ADC counts, gauge IDs, uncertainty, date and alignment. Recalibrate after mounting changes or drift.

| Axis | Lower | Midpoint | Upper | Counts low / mid / high |
| --- | ---: | ---: | ---: | --- |
| shoulder (rad) | −2.60 | 0 | 2.60 | pending |
| elbow (rad) | 0.15 | 1.45 | 2.75 | pending |
| lift (m) | 0 | 0.020 | 0.040 | pending |
| gripper gap (m) | 0 | 0.016 | 0.032 | pending |

The review tool computes a two-point linear model and checks the midpoint. It rejects spans under 700 counts, readings outside 50–973 counts, or a midpoint residual over two counts. These thresholds test the telemetry contract. They do not establish mechanical accuracy, repeatability or protective limits. Independent calibration and safety checks still apply.

See the [OSHA robotics technical manual](https://www.osha.gov/otm/section-4-safety-hazards/chapter-4) for background on hazards, assessment and safeguarding. Follow local requirements and the selected equipment manuals.
