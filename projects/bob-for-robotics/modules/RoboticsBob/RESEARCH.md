# RoboticsBob research and workflow map

## Why a simulated lidar scan disappears

A [Nav2 user debugging a Gazebo simulation](https://robotics.stackexchange.com/questions/117777/rviz-message-filter-dropping-message-frame-base-scan-earlier-than-transf) saw scans rejected despite enabling simulation time. [A separate developer using namespaces](https://robotics.stackexchange.com/questions/110045/cant-produce-map-with-namespaced-slam-toolbox) reported a full queue. These are examples of user symptoms. A warning alone cannot distinguish missing data, incompatible endpoints, broken frame paths or time skew. The roles below are inferred from public reports and documentation. No interviews or hardware trials were conducted.

| User and question | Workflow and evidence | What interrupts the workflow | Recovery |
| --- | --- | --- | --- |
| ROS 2 integrator investigating a silent subscriber | `match` compares resolved names, message types and the publisher's offered reliability and durability with the subscriber's requests. Report each mismatch. | A best-effort offer cannot meet a reliable request. Middleware defaults can be unresolved. | Obtain actual endpoint profiles in the same isolated simulator session. Have the owner review any policy change. |
| Perception engineer evaluating a recorded scan | `inspect` counts usable rays against a stated review threshold and checks angle geometry and the expected frame. Report the first-ray time, finite range extrema and discarded readings. | A scan can arrive with mostly invalid beams, swapped frame names or a truncated array. | Verify export settings, manufacturer range limits and frame prefix. Compare a second sample with the original threshold. |
| Navigation developer tracing a missing transform | `trace` follows a sensor back to a specified ancestor. Check that the requested time falls inside each dynamic edge's observed window. | Missing ancestors, cycles, competing parents, clock resets and timestamps outside the capture interval invalidate the inference. | Export one clock epoch with both static and dynamic transforms. Confirm the exact timestamp with tf2 in isolation. |

## When individual checks pass but a report still fails

A simulation lead handing off a run needs correlated evidence. [ROS 2 bag documentation](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Tutorials/Beginner-CLI-Tools/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.rst) describes recording multiple topics and inspecting recording metadata, topic names, counts and types. The `reconcile` workflow reruns all three checks and compares the capture aliases, scan topic, message type, sensor frame and first-ray time. An individually valid trace can describe a different run. Re-export from the original recording on disagreement and have a second engineer verify provenance.

## What a simulated arm posture can tell us

The native RoboticsBob tabletop-arm workflow extracts the movable joints of a reviewed URDF. The [MoveIt Setup Assistant guide](https://moveit.picknik.ai/main/doc/examples/setup_assistant/setup_assistant_tutorial.html) identifies checking configured joint limits as part of developing poses. A lab instructor comparing a student's captured pose to a different model revision can easily overlook renamed joints, mixed units or a shuffled array.

The `compare` workflow joins the two exports by name, checks bounded positions against supplied limits and reports mismatches. On missing joints, unsupported joint types or conflicting bounds, recover the exact model and a complete simulated sample. [ROS JointState](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/JointState.msg) defines radians and meters. [MoveIt configuration](https://moveit.picknik.ai/main/doc/how_to_guides/moveit_configuration/moveit_configuration_tutorial.html) explains additional constraints outside the URDF. A sample within declared bounds cannot establish collision avoidance or readiness for physical testing.

## Technical basis

* [ROS 2 Jazzy QoS compatibility tables](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Concepts/Intermediate/About-Quality-of-Service-Settings.rst) distinguish matching from availability of historical samples. [rclpy TopicEndpointInfo](https://github.com/ros2/rclpy/blob/jazzy/rclpy/rclpy/topic_endpoint_info.py) supplies endpoint type and profile metadata.
* [LaserScan](https://github.com/ros2/common_interfaces/blob/jazzy/sensor_msgs/msg/LaserScan.msg) specifies units, first-ray timing and inclusive range limits. The minimum usable fraction is a project choice.
* [Nav2 state estimation](https://docs.nav2.org/jazzy/getting_started/navigation_concepts/state_estimation/) describes the usual map, odometry, base and sensor chain. [ROS 2 tf2 debugging](https://github.com/ros2/ros2_documentation/blob/jazzy/source/Tutorials/Intermediate/Tf2/Debugging-Tf2-Problems.rst) separates frame lookup from timestamp errors. [TFMessage](https://github.com/ros2/geometry2/blob/jazzy/tf2_msgs/msg/TFMessage.msg) contains [TransformStamped](https://github.com/ros2/common_interfaces/blob/jazzy/geometry_msgs/msg/TransformStamped.msg) records.

## Scope of the extension

The existing RoboticsBob workspace guides ROS 2, tf2 and rosbag2 checks through its runtime skill. Its task resolver returned no match for this combined diagnosis. This extension gives each check a repeatable local decision on JSON exports. All examples are synthetic. A successful report warrants human review of a capture. Physical operation, live graph discovery, bag playback and changes to settings remain outside this tool.
