# RoboticsBob 3.1.0-alpha.1 for IBM Bob

RoboticsBob connects digital robot design and simulation with maintenance, warehouse dispatch and assembly verification. It tracks what the robot attempted, which outcomes were confirmed and where an operator had to intervene.

**[Download RoboticsBob](https://github.com/Sheldonos/RoboticsBob/raw/refs/heads/main/downloads/bob-for-robotics.zip)** · [Verify the ZIP](SHA256SUMS) · [Browse the source](projects/bob-for-robotics/modules/RoboticsBob) · [Read the release assessment](projects/bob-for-robotics/modules/RoboticsBob/docs/enterprise-readiness.md)

## Try the offline lab

1. Download and extract the project ZIP. Keep the hidden `.bob` folders. For a Git checkout, open `projects/bob-for-robotics` instead.
2. From the `bob-for-robotics` folder, open `modules/Start.html` in a browser. No installation is required for playback. Open `modules/Engineering.html` for arm designs, drawings and fault replays.
3. To use the RoboticsBob mode, open `modules/RoboticsBob` as its own project in IBM Bob. Follow the [installation instructions](projects/bob-for-robotics/modules/RoboticsBob/docs/quickstart.md) and [enterprise guide](projects/bob-for-robotics/modules/RoboticsBob/docs/enterprise.md). The outer folder has a separate [analyst and reviewer exercise](projects/bob-for-robotics/README.md).

| Simulation | What to inspect |
|---|---|
| [Industrial maintenance](projects/bob-for-robotics/modules/RoboticsBob/docs/maintenance.md) | Trace two alerts to one work order, recover a lost reply and reject an unsuccessful repair. |
| [Warehouse operations](projects/bob-for-robotics/modules/RoboticsBob/docs/warehouse.md) | Compare two dispatch policies on identical shifts with 30 mobile robots and 1,000 orders per shift. |
| [Robotic assembly](projects/bob-for-robotics/modules/RoboticsBob/docs/assembly.md) | Compare connector placement after a camera shift, replay a missed grasp and inspect assisted recovery. |

[25 enterprise workflows](projects/bob-for-robotics/modules/demonstrations/coverage.csv) · [Test results](projects/bob-for-robotics/modules/evidence/enterprise/tests.json) · [Safety and governance](projects/bob-for-robotics/modules/RoboticsBob/docs/governance.md)

This alpha uses synthetic data and local simulations. Live enterprise integrations and physical deployment remain unverified. It has no IBM product certification or authorization to operate equipment.

## Distribution and license

This repository preserves the verified RoboticsBob project and ZIP from IBM Bob Assets. Links inside the original package to that private collection require separate access. Use the download and checksum links above for this standalone copy.

The [MIT license](projects/bob-for-robotics/modules/RoboticsBob/LICENSE) applies to code owned by the project owner. See the [scope notice](projects/bob-for-robotics/modules/RoboticsBob/NOTICE.md) for other materials.
