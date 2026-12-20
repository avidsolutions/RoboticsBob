# RoboticsBob 3.1.0-alpha.1

RoboticsBob connects robot design and simulation with maintenance, fleet operations and evidence of business outcomes. **Offline enterprise alpha. Physical operation and production deployment remain on hold.**

**[Download the complete RoboticsBob project](https://github.com/Sheldonos/ibm-bob-assets/raw/refs/heads/roboticsbob-v3.1.0-alpha.1/downloads/bob-for-robotics.zip)** · [Release checksums](https://github.com/Sheldonos/ibm-bob-assets/blob/roboticsbob-v3.1.0-alpha.1/SHA256SUMS)

Extract the ZIP and open `modules/Start.html` for the interactive lab. Open the `modules/RoboticsBob` folder itself in IBM Bob to use the RoboticsBob mode, 24 skills and 17 commands. Keep the hidden `.bob` directory. The outer project retains the analyst and reviewer exercises for tracking an occluded object. This independently maintained package has no IBM product certification.

Start with the [enterprise guide](docs/enterprise.md). Review the [audit and release gates](docs/enterprise-readiness.md), [capability registry](registry/enterprise.json), [25 workflows](enterprise/opportunities.json), [security](docs/governance.md) and [MIT license scope](NOTICE.md). From a verified Python environment, run the following to generate a separate report.

```sh
python -B -m enterprise demo ../operations --benchmark
python -B -m enterprise verify ../operations
```

Open `../operations/index.html`. The offline tour includes [maintenance](docs/maintenance.md), [warehouse dispatch](docs/warehouse.md), [learning](docs/assembly.md), opportunity scoring, cash assumptions and evidence review. Keep the source directory separate from run outputs.

## Engineering core 3.0.0-alpha.1

Build and inspect a small simulated robot arm from a short description. The example uses two horizontal links, a vertical slide and parallel fingers to move a 20 mm cube. It writes engineering files, trains a joint waypoint model, tests failures, stages a local candidate and measures a fresh simulation. **Physical operation, hardware acceptance, fabrication release and production use are on hold.**

[Installation and first build](docs/quickstart.md) · [Digital architecture](docs/architecture.md) · [Integration audit](integrations/audit.csv) · [Original diagnostic lab](LAB.md) · [Safety and security](docs/safety.md)

In IBM Bob, open this extracted folder with its hidden .bob directory. Select RoboticsBob. Use `/roboticsbob-plan` to inspect the assumptions or `/roboticsbob-demo` to request a synthetic build. Mode discovery is separate from authenticated model evaluation.

After installing the project environment, this fixed demonstration runs without an account, hardware, GPU or simulator service.

```sh
python -B -m rb demo ../PicoSCARA-demo
python -B -m rb verify ../PicoSCARA-demo
```

Open `../PicoSCARA-demo/operation/replay.html` in a browser. Inspect `analysis/comparison.json` and `qualification/acceptance.json` before relying on the run. Measurements and labels are simulated. The demo never invokes a plant controller, slicer, printer or board uploader.

## How to use the results

| Need | Guide | Generated evidence |
|---|---|---|
| Examine drawings, sourcing and structural assumptions | [Mechanical engineering](docs/mechanical.md) | mechanical/drawing.svg, parts, BOM, assessment and fabrication notes |
| Inspect signal paths, board, monitor and mock ROS package | [Controls](docs/controls.md) | controls/wiring.svg, monitor.kicad_pcb, monitor, ros_ws |
| Review physics and cross-check the description | [Simulation](docs/simulation.md) | simulation/scene.xml, picoscara.urdf, telemetry.csv |
| Annotate data, retrain and compare policies | [Learning](docs/learning.md) | vision, training, qualification, bundle and operation |
| Verify the project or request independent review | [Evidence gates](docs/safety.md) | state.json, events.jsonl and role-bound report receipts |
| Investigate a missing scan or out-of-bounds joint | [Field guide](GUIDE.md) | match, inspect, trace, reconcile and compare reports |
| Explore mobile navigation separately | [Navigation lab](docs/navigation.md) | simulated grid, scans and coordinated routes |
| Extend and test the software | [Developer guide](docs/developer.md) | release inventory, regression ledger and CI |
| Identify unfinished work | [Readiness](docs/readiness.md) | digital results, missing capabilities and acceptance gates |

The deployed unit here is a local simulation data bundle. The arm design uses component envelopes and provisional ratings. Passes from a rigid-body model provide no physical clearance, material, equipment or safety approval. This is an independent experimental package for use with IBM Bob.


## Native workspace setup and recovery

Set up a robotics workspace around one engineering goal. Begin with a local demonstration, qualify only the interfaces the task needs, and preserve version and data evidence for the next shift.

From this directory, run `python3 robotics.py demo` (Python 3.10+). A synthetic object was last seen on tray A, the view became occluded, and a later sighting placed it on B. The output gives the historical and current evidence. Run `python3 robotics.py plan beginner gripper` or `python3 robotics.py plan expert fleet` to select a starting stack. Run `python3 robotics.py show tripo` for the interface and first check. These commands work without a network, robot, account, or GPU.

For a persistent setup, use the start and resume commands in [Year-one operations](OPERATIONS.md). The setup tool reports local package versions or executable presence only for the selected starting stack.

[Browse the integration directory](integrations/README.md) · [Year-one operations](OPERATIONS.md) · [First-session skill](.bob/skills/robotics-setup/SKILL.md) · [Provider probes](providers.py)

The direct adapters support Tripo v3 balance and existing-job reads, Onshape document metadata with an existing OAuth token, and a local CadQuery round-trip. The catalog also contains guided interfaces operated through their upstream clients. Local contract tests cover response handling using fixtures. Live account, optional CAD environment, Bob IDE activation and physical acceptance are recorded by each installation.

## Describe what you want the robot to do

Ask Bob to reconstruct a workshop from phone footage, make a printable wrist-camera bracket, or investigate a gripper that keeps dropping a part. Bob finds the applicable workflow and reads the relevant upstream material when needed. Each route includes a first action, required inputs and a measurable result. The checkout stays small and the local selection works offline.

To inspect the same route from a terminal, run `python3 robotics.py task "Teach the arm by showing it how to sort parts"`. Use `--load` to read a digest-checked public reference or `--checkout DIR` to inspect it in an existing upstream checkout. The reBot route also extracts the actual joint names and limits from the reviewed URDF. Selecting a route does not install dependencies. The [task skill](.bob/skills/robotics-task/SKILL.md) covers compound goals, existing pins and evidence.
