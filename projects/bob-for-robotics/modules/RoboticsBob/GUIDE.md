# RoboticsBob field guide

Use a de-identified JSON export from one isolated simulation. Start with the synthetic cases in `examples/`. Keep the recording ID, simulator version, ROS distribution, middleware, units, model revision and clock epoch in your own experiment log. Never attach a physical device to run these checks.

## Investigate a dropped scan

1. **Match the endpoints.** In `examples/match.json`, a RELIABLE publisher covers a BEST_EFFORT subscriber on `/sim/scan`. Swapping them in `match-hold.json` blocks this pairing. For each side supply the resolved `topic`, `topic_type`, and uppercase `reliability` and `durability`. From a saved rclpy TopicEndpointInfo export, take `topic_type`, `qos_profile.reliability.name` and `qos_profile.durability.name`, then add the resolved topic. SYSTEM_DEFAULT and UNKNOWN need clarification. Both sides must specify TRANSIENT_LOCAL for a historical QoS match. Remaining policies, history depth, type hashes and delivery require independent checks.
2. **Inspect the sample.** Put the ROS 2 LaserScan object under `scan`, alongside `expected_frame` and a project-defined `min_valid_fraction` in (0, 1]. Use meters, radians and seconds. Preserve missing or nonfinite ranges as JSON null in their original slots. Include the header, angular limits and increment, range bounds and ranges. Timing fields and intensities are optional. This profile uses an inclusive last angle, with tolerance of 0.00001 radians or one part per million, whichever is greater. Verify driver conventions before interpreting a hold. The example has one missing ray, two at the limits and one interior value. Three of four qualify. Missing returns give no evidence of free space.
3. **Trace the frame.** Use the scan's `header.frame_id` as `sensor` and copy its `header.stamp` to `stamp`. Choose a distinct `ancestor`, such as `map`. Put TFMessage objects under `tf` and `tf_static`. Concatenate the `transforms` arrays of consecutive messages per topic in capture order. Use one static definition per child. Keep each TransformStamped's header and child_frame_id. The transform payload is optional because this check uses topology and timestamps. Keep the same simulation clock throughout.
4. **Hand off the evidence.** In the example, the first ray at 10 seconds falls between 9 and 11 seconds on both dynamic links. In `trace-hold.json`, it predates both windows by one second. Give the reviewer the exact path and windows, plus the next check. Here that means recovering earlier transform history from the same capture. Never shift timestamps to force an apparent match.

The trace checks for a unique source per child and increasing dynamic stamps throughout the supplied export. It checks cycles along the sensor's ancestry and time coverage up to the requested ancestor. A window can hide internal gaps. A reviewer still needs to check tf2 lookup, transform values and calibration in an isolated simulator.

## Reconcile the evidence before handoff

Use `examples/reconcile.json` to supply the original three requests under `match`, `inspect` and `trace`. Add `scan_topic` from the recording metadata and `captures` with a distinct field for each route's original session alias. Use one alias per simulation clock epoch. The combined report reruns the underlying checks. It also requires matching aliases, topic, LaserScan type, frame and first-ray time down to the nanosecond. These are consistency checks on supplied metadata. A reviewer still needs to verify the recording and the aliases.

**Worked handoff.** All three component reports in `examples/reconcile-hold.json` pass their own checks. The trace came from run_28 while the endpoints and scan came from run_27. Keep the report on HOLD. The simulation lead should recover the transforms from run_27 and rerun the check. A second engineer can then confirm the 10-second request against the original capture. Keep both reports with their recording digests.

## Review a simulated tabletop arm

Use `examples/compare.json` for an independent lab exercise. The state lists slide first and elbow second. The model lists them in reverse order. The reported elbow value is −1.2 radians at the lower bound. The held case places the slide at 0.041 m, 1 mm above its model limit.

* `model` contains the model name, optional link count and `movable_joints` array. Each entry needs a unique name, type and limits. Each bounded revolute or prismatic joint needs lower and upper values. Numeric strings are accepted in URDF limit attributes. Unsupported joint types require separate review.
* `state` accepts a ROS 2 JointState object with header, names in `name` and aligned `position` values. Optional velocity and effort arrays must be empty or aligned. The comparison covers positions only. Check the exact model revision separately. Planner overrides, mimic constraints, trajectory dynamics and collisions are outside this check.

## Local API and limits

Call `engine.run(route, data)` with a route name and parsed JSON object. REVIEW means the supplied evidence passed the selected checks. HOLD includes issues and a recovery step. Invalid inputs raise ValueError. Use finite numbers in the supported interval from −1e38 to 1e38. Timestamps require signed 32-bit `sec` and integer `nanosec` from 0 to 999999999. Names use letters, digits, underscores and slash-separated segments up to 256 characters total. Only resolved topics begin with a slash. The engine accepts at most 65,536 beams, 4,096 transforms per stream and 512 joints. It opens no files or connections, starts no ROS node and sends no commands.

## Continue with the original workspace

In a separate checkout of the assets repository, open `packages/unpacked/RoboticsBob` and follow its AGENTS.md. Run `python3 robotics.py show tf2` for the native interface guide or `python3 robotics.py task "inspect a tabletop arm" --capability rebot` to resolve the arm workflow. A successful reviewed local checkout inspection with `--checkout DIR` yields `evidence.model` for the compare input. Keep the model digest with the simulation log. The synthetic examples need no checkout.

Use the original OPERATIONS.md journal procedure for longer experiments. Label example reports as fixtures. A local validation of exported data alone cannot establish a successful simulator run or authorize hardware use.
