# A shared aisle for two mobile robots

This optional lab maps a synthetic room from 45 lidar scans, estimates a survey robot’s position and plans a coordinated exchange of two robots’ starting points. It runs on a fixed fixture offline. No ROS installation, model service, credentials, devices or motion commands are involved.

From the RoboticsBob project root, use Python 3.12 and a fresh output directory.

```sh
python -B -m rb.navigation ../aisle-lab
python -B -m unittest discover -s rb_tests -p 'test_navigation.py' -v
```

Open `routes.svg` and then inspect rows 5 through 9 by tick in `schedule.csv`. Robot A heads east across the only opening. Robot B waits just beyond the opening, steps into a side aisle and returns after A passes. The diagram offsets the two lines slightly so you can see both paths. The CSV uses actual integer cell coordinates and holds a parked robot at its goal.

## What the measurements mean

| Measurement | Reference run | Interpretation |
| --- | ---: | --- |
| Odometry error | 132.07 mm RMS | Integrating wheel motion alone accumulates the injected bias. |
| Fused error | 6.61 mm RMS | Each update corrects the wheel prediction using a separate synthetic overhead marker measurement. |
| Observed cells | 223 of 247 | All 223 known states match the independent fixture. The planner excludes the other 24. |
| Independent-route conflict | Tick 6 | The two shortest uncoordinated plans place both robot centers in the same cell. |
| Coordinated finish | Tick 15 | Robot A arrives after 12 ticks. B arrives after 15. |
| Smallest robot-to-robot gap | 21.42 mm | Minimum distance between the edges of the ideal discs over all continuous path segments. |
| Wall gap lower bound | 40 mm | A 60 mm radius disc follows axis-aligned centerlines on a 200 mm grid. |

The fixture uses a known starting pose and fixed world heading. Each scan contains four rays in east, north, west and south order, starting at angle zero. The original RoboticsBob `inspect` engine checks frame, ranges and beam geometry. This lab additionally requires one complete scan per expected timestamp, a centered sensor position and an endpoint consistent with a cell face. Free cells lie before the first hit. The hit cell is occupied. Contradictory observations stop mapping.

The two position axes use independent scalar Kalman updates with assumed 8 mm motion and 10 mm observation standard deviations. An observation over 45 mm from the predicted coordinate stops the case. The synthetic wheel deltas contain a deterministic bias. The marker and range perturbations are deterministic as well. The reported accuracy describes this fixture only. Position estimation depends on the external marker and the known heading. It does not implement general SLAM, loop closure, yaw estimation or live camera-based marker detection.

Space-time A* gives A priority and reserves each cell and traversal. B can wait, travel one cardinal cell or yield in a side aisle. B may never exchange edges with A simultaneously or occupy a future reserved goal permanently. A second check minimizes the center separation of each pair of simultaneous, constant-speed line segments, including parked intervals. The planner has a 60-tick horizon and can miss solutions requiring a different priority order.

## Outputs and failure review

- `survey.json` preserves synthetic wheel deltas, marker coordinates and ROS-compatible scan fields. `pose.json` shows both estimates for every update.
- `map.json` records 0.2 m cell spacing. Rows start at y = 0 and increase northward. A period marks observed free space, a hash marks an obstacle and a question mark marks unknown space.
- `schedule.csv`, `routes.svg` and `summary.json` contain the plan, drawing and scored results. A passing report always records `physical_authorized` as false.

Exit code 2 indicates a hold. Resolve invalid or corrupted survey data, unexpected timestamps, impossible paths and occupancy conflicts before retrying in another fresh directory. Do not treat a partially written folder as a valid result. Tests exercise disconnected maps, swap conflicts between samples, sensor faults, false localization, invalid moves, parked goals and reproducible output.

This is a geometric example for two holonomic discs. It assumes ideal synchronized travel in a static room. It omits acceleration, steering, traction, execution latency, dynamic obstacles, uncertainty inflation, braking, hardware communication and independent protective controls. The computed gaps and tick counts cannot be used as physical safety limits or travel times.
