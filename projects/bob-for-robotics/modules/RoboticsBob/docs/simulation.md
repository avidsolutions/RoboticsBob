# PicoSCARA simulation and replay

This is an offline tabletop manipulation experiment. Its simulated contacts, loads and positions do not qualify any physical robot. The simulator opens no ports, needs no hardware credentials and sends no device commands.

## Reproduce a trial

Use the platform's Python 3.12 environment from the package directory. The tested headless dynamics stack used MuJoCo 3.6.0 and NumPy 2.4.6. Use a new output path for each run.

```sh
python -B -m unittest discover -s rb_tests -p 'test_sim.py' -v
python -B - <<'PY'
from pathlib import Path
from rb import sim
spec = dict(name="PicoSCARA", link1_mm=120, link2_mm=100, payload_g=10, cube_mm=20)
print(sim.build(spec, Path("trials/nominal")))
print(sim.run(spec, Path("trials/obstacle"), fault="obstacle"))
PY
```

Open `trials/nominal/replay.html` locally. Play through the motion, scrub a frame or jump to **Transfer**. The arm, jaws, cube yaw and lift plot come from measured simulation samples. The top view cuts away the palm and lift assembly for visibility and draws symmetric jaws from their total measured gap. The destination circle is the commanded XY point. The viewer is self-contained and requires JavaScript. The CSV is the alternative for offline analysis.

In a complete platform project, `simulation/` is the analytic reference. The learned rollout is in `operation/`. Its separate `policy-result.json` includes error against the requested destination. The physics replay reports error against the predicted command, which can differ.

| File | Contents |
|---|---|
| `picoscara.urdf` | Rigid-body model, collision proxies and ROS 2 mock interfaces |
| `scene.xml` | MuJoCo model with a table, free cube, position actuators, sensors and initial keyframe named `ready` |
| `plan.json` | Geometry, load, true cube position, commanded points, fault selection and eight motion segments |
| `telemetry.csv` | Measured and target positions, tool and cube coordinates, contact count, unexpected contact pairs and cube yaw |
| `result.json` | Outcome, reason, limits observed, lift, placement residual, contact evidence, engine version and step count |
| `replay.html` | Interactive playback of the recorded run, including the last frame on a stop |

Opening the scene alone will not run the Python trajectory. Reset to the `ready` keyframe for the initial pose. Use `sim.run` to regenerate the model and advance the measured task. The adapter generates XML from parameters. It does not execute arbitrary XML from an uploaded file.

## Coordinates, constraints and dynamics

The table is Z = 0. The origin is the shoulder axis and positive elbow rotation is counterclockwise from above. SI units apply throughout the trajectory, CSV and model interfaces. The five-field specification uses millimetres and grams. Supported upper and forearm lengths are 110–130 mm and 90–110 mm. The block is a 20 mm cube weighing 1–20 g. Nominal pickup is (140, 40) mm and placement is (100, 130) mm.

The starting joint coordinates are (0, 1.45, 0.033, 0.031). The wrist axis follows two planar rotations. `sim.ik(spec, x, y)` selects the positive elbow solution via the cosine law. `sim.fk(spec, shoulder, elbow)` returns planar XY. The planner rejects positions outside the arm's reach and joint limits, within the base and swept tool envelope, or less than 35 mm apart. The end-effector orientation is mechanically coupled to the sum of the two rotations. The cube's initial yaw follows the exact IK at the **true** cube coordinate. Pick and place commands can differ from true object and goal locations. Arbitrary initial object yaw is outside this benchmark.

| Axis | Range | Speed cap | Simulated actuator bound |
|---|---:|---:|---:|
| Shoulder | −2.60 to 2.60 rad | 1 rad/s | 0.30 N m |
| Elbow | 0.15 to 2.75 rad | 1 rad/s | 0.30 N m |
| Lift | 0 to 40 mm | 60 mm/s | 8 N |
| Full gripper gap | 0 to 32 mm | 60 mm/s | Two compliant pads, each 2 N |

The trajectory approaches at height, descends, closes the jaws, lifts, transfers, lowers, releases and retracts. Quintic interpolation starts and ends each segment at rest. Durations bound commanded velocity to 80% of each cap and acceleration to 2 rad/s² or 0.5 m/s². Every segment has 180 ms of settling time. A 17 mm gap command against a 20 mm cube creates spring loading in the simulated jaw drives. The gap command is never a recommended hardware setting.

The [MuJoCo model](https://mujoco.readthedocs.io/en/stable/XMLreference.html) uses a 1 ms step, implicit-fast integration, elliptic friction and a gravity load on the cube. It includes ideal counterbalance on the moving lift and pads. The free cube has six degrees of freedom and no attachment constraint. Pickup requires bilateral frictional contact. The collision screen checks active contacts every step. MuJoCo filters same-body and adjacent assembly geometry, including the shoulder base interface. Those fits need separate mechanical checks. Component shapes are simple envelopes with assigned masses, lumped drive inertia and ideal encoders. Flexure, backlash, temperature, tolerances and measured friction are unverified.

The five-element speed and effort peaks in `result.json` follow shoulder, elbow, lift, left jaw, right jaw order. The CSV combines the two jaw displacements into one gap. The reported tool center lies on the lift axis at the jaw tips, 2 mm above the table at zero lift. Cube Z is its center height. Lift subtracts the resting center height of 10 mm. Successful traces are decimated to 50 Hz after dynamics integration. A stopped trace may end with a final off-grid sample. `contacts` counts active contact points including intended table support. `unexpected_contacts` counts distinct unexpected geometry pairs.

## Acceptance and failed trials

A successful run satisfies the following measured gates.

* No unexpected contact pair, simulation warning, nonfinite sensor value or joint, velocity or actuator violation.
* Bilateral pad contact through raise, transfer and lower, with at least 24 mm of lift throughout transfer.
* Release with table support and both jaws clear. Cube center height must be within 0.5 mm of resting height. Residual linear and angular speeds must be at most 1 mm/s and 0.01 rad/s.
* Final XY error at most 3 mm from the placement command. The learned task additionally checks final XY error against the goal.

`sim.build(spec, out)` raises on failure. `sim.run(spec, out, pick=..., place=..., cube=..., fault=...)` returns a failure packet for dynamic stops and raises on invalid parameters. Coordinates are two-element pairs in metres. The fault selectors exercise the following outcomes.

| Fault | Expected observation | Review before a fresh run |
|---|---|---|
| `obstacle` | A 34 mm block obstructs the cube during transfer. The collision gate stops the experiment. | Inspect the recorded pair and path. Revise the scene or trajectory and requalify. |
| `jam` | Both jaw drives stay open. No bilateral grip develops. | Check gap tracking and contact alignment. |
| `encoder` | The injected feedback heartbeat stops and the monitor detects 40 ms of staleness. | Check timestamps. The saved simulation trace retains ground truth. |
| `stop` | A simulated operator stop ends the trial during approach. | Preserve the report. Simulation stops do not test hardware interlocks. |

There is no automatic restart. Check the cause and rerun in a fresh directory. A rejected trial remains evidence of that rejection.

## Independent URDF cross-check with Drake

The optional adapter uses Drake 1.60.0 and NumPy 2.5.5 on CPython 3.12. Keep its dependencies separate. From the package directory, substitute the actual absolute project path below.

```sh
uv venv ../drake-env --python 3.12
uv pip install --python ../drake-env/bin/python --only-binary :all: drake==1.60.0 numpy==2.5.5
../drake-env/bin/python -B -m rb.sim_drake /path/to/project/operation
../drake-env/bin/python -B -m rb_tests.test_sim_drake /path/to/project
```

The first command after installation prints one JSON report to stdout and exits nonzero on failure. The regression command requires the full project, including both generalization trials and the obstacle trial. It checks four successful runs and rejection of an obstacle failure, altered XML, altered tool coordinates, an out-of-range joint and missing samples. The negative checks operate on private temporary copies. No network calls or credentials are needed after installation.

The verifier regenerates the expected URDF and requires byte equality with the supplied artifact before [Drake parsing](https://drake.mit.edu/pydrake/pydrake.multibody.parsing.html). It removes the mock control block and the virtual gap coordinate. Each measured half-gap is assigned to a real pad coordinate. It uses [MultibodyPlant and SceneGraph](https://drake.mit.edu/pydrake/pydrake.multibody.plant.html) to compare imported joint limits, recalculate the tool position at every sample, check positive-definite inertia and the unloaded lift holding force, and reject sampled self-penetration above 0.1 µm. The 20 nm pose tolerance checks model and CSV arithmetic consistency only. Drake does not repeat the grasp dynamics, check equipment or certify safety. Sampled self-collision checks can miss collisions between frames. Digest identity and operator review still belong to the project workflow.

For ROS 2, see [the controls guide](controls.md) and the [Jazzy mock component reference](https://control.ros.org/jazzy/doc/ros2_control/hardware_interface/doc/mock_components_userdoc.html). The virtual gap joint is commanded in metres. Each opposing pad mimics half that value. ROS 2 execution needs an independently configured environment. This trial does not validate a ROS controller or physical motion.

## Sensitivity sweep

Run `python -B -m rb_tests.test_sim_sensitivity > sensitivity.json` separately from the default test discovery. This optional experiment runs four geometries and loads, each with five commanded pickup offsets. It holds the cube still while shifting the pickup command by zero or ±0.5 mm along one axis. The output includes expected criteria, actual result, telemetry digest and status for every combination. The sweep returns nonzero on failure. Its temporary simulation directories are discarded. Rerun `sim.run` with the row's spec, true cube and pickup coordinates to retain an individual trace. The limited perturbations do not bound field reliability.
