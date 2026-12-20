# RoboticsBob 3.1 enterprise alpha

Open **[the interactive enterprise lab](modules/Start.html)** in a browser after extracting the ZIP. The six views cover maintenance, fleet dispatch, robotic assembly, opportunities, economics and audit evidence. No installation is required for playback. Use the [engineering desk](modules/Engineering.html) to inspect both arm designs and replay faults.

Open **[modules/RoboticsBob](modules/RoboticsBob/README.md)** as its own project in IBM Bob to load the RoboticsBob mode, 24 skills and 17 commands. Keep the hidden .bob directory. Start with the [operator guide](modules/RoboticsBob/docs/enterprise.md). Run `/roboticsbob-enterprise` for a local simulation with the verified Python environment active.

- [Inspection and work order recovery](modules/RoboticsBob/docs/maintenance.md) · [30-robot replay](modules/demonstrations/warehouse/replay.html) · [Connector comparison](modules/demonstrations/assembly/comparison.html)
- [25 enterprise opportunities](modules/demonstrations/coverage.csv) · [234 regression tests](modules/evidence/enterprise/tests.json) · [Release assessment](modules/RoboticsBob/docs/enterprise-readiness.md)
- [MIT license](modules/RoboticsBob/LICENSE) applies to project-owner code. [Review the scope](modules/RoboticsBob/NOTICE.md) for other materials.

All results are simulated. Production, live enterprise integration and physical deployment remain on hold. The outer workspace below preserves the original evidence exercises and reviewer mode.

## Original robotics evidence lab

[First shift · Robotics observer](DAY_ONE.md) · [Handoff form](templates/shift-handoff.md)

Which tray has the most recent supported sighting?

Order observations by time, retain the occluded interval and distinguish a last-known location from a current observation.

## First run

1. Open [the searchable guide](static/index.html) locally or follow [the lab](LAB.md). Keep the hidden `.bob/` folder. From the extracted project root run `python3 -B lab/run.py` with Python 3.12.
2. Compare the result with [the worked review](examples/worked-review.md). The last sighting before occlusion is on tray A. The later observation supports tray B. Neither observation explains the intervening movement.
3. In IBM Bob open this project root. Select **Robotics evidence · Analyst** and enter `/robotics-review`. The operator runs the terminal check. Paste the observed result for review. Select **Robotics evidence · Reviewer** to save a new Markdown file in `reports/`.

- [/robotics-review](workflows/robotics-review.md) · Compare sources and explain the decision.
- [/robotics-replay](workflows/robotics-replay.md) · Check an independent result and isolate the first mismatch.
- [/robotics-handoff](workflows/robotics-handoff.md) · Prepare a draft for the robotics engineer.

[Prompts](PROMPT_LIBRARY.md) · [Decision record](templates/review.md) · [Connected pilot](CONNECTED_PILOT.md) · [Sources](SOURCES.md)

## Included modules

The root commands review local evidence. Open a module in its own window for its original modes and deeper workflows. Follow its setup instructions before enabling any optional tool. The root lab needs no account.

| Module | Local starting point |
| --- | --- |
| [RoboticsBob object tracking under occlusion](modules/RoboticsBob/README.md) | `python3 -B lab/run.py --case RoboticsBob` |

Independent project · Experimental · Local exercises only. IBM extensions and site approvals are separate. For an optional loopback presentation run `python3 server.py` and open the printed address.
