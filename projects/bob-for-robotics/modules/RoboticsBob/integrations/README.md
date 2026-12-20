# Robotics integration directory

Choose by the task and installed hardware. Beginner, lab, expert and optional describe useful entry points. The support column distinguishes a direct package probe from an upstream-client procedure. Use `python3 robotics.py show ID` for access prerequisites. Match the upstream documentation to the installed release even when a link follows the latest branch.

## Design

| Interface | Entry | Surface | Support | First acceptance check |
|---|---|---|---|---|
| [Tripo3D](https://developers.tripo3d.ai/en/docs/task-lifecycle) | optional | Cloud REST | direct-probe | Read the existing task ID and status; retrieve the visual mesh while retained. |
| [CadQuery](https://cadquery.readthedocs.io/en/stable/importexport.html) | beginner | Python CAD | direct-probe | Export a dimensioned coupon as STEP and reimport it; compare its bounding box in mm. |
| [OpenSCAD](https://openscad.org/documentation.html) | beginner | Local CLI | guided | Render the supplied coupon with the installed CLI and inspect its extents. |
| [FreeCAD](https://github.com/FreeCAD/FreeCAD) | beginner | Desktop Python | guided | Open an example document; inspect a solid and its dimension units in the Python console. |
| [Onshape](https://onshape-public.github.io/docs/api-intro/explorer/) | optional | Cloud REST | direct-probe | Read the selected document ID in the API Explorer with read access; pin a version or microversion before export. |
| [Autodesk Fusion](https://help.autodesk.com/view/fusion360/ENU/?guid=GUID-7B5A90C8-E94C-48DA-B16B-430729B734DC) | optional | Desktop API | guided | Read a sample design parameter and its units using a local script. |
| [Blender](https://docs.blender.org/api/current/) | optional | Python mesh API | guided | Import a sample GLB; inspect dimensions, transforms, normals and triangle count. |
| [KiCad](https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/index.html) | lab | Desktop IPC | guided | Use the selected PCB editor session to compare track count with the fixture ticket. On KiCad 9/10 the IPC session requires the GUI. |
| [text-to-cad](https://github.com/earthtojake/text-to-cad) | optional | Parametric part design | guided | Extract mounting-hole centers, bore diameter, thickness and units from the request or drawing. Build a parametric solid with the available CAD tooling. |

## Fabrication

| Interface | Entry | Surface | Support | First acceptance check |
|---|---|---|---|---|
| [Moonraker / Klipper](https://moonraker.readthedocs.io/en/latest/external_api/introduction/) | lab | Printer HTTP | guided | Read printer information and idle state on the configured bench network. |
| [OctoPrint](https://docs.octoprint.org/en/master/api/) | optional | Printer REST | guided | Read the server version with an application key where required; inspect job status. |
| [PyVISA](https://pyvisa.readthedocs.io/en/latest/) | lab | Instrument SDK | guided | Enumerate configured resources and query identity on one known compatible instrument. |
| [Phidget22](https://www.phidgets.com/docs/Programming_Resources) | lab | Load-cell DAQ SDK | guided | Read an identified bridge channel with an unloaded fixture; record serial and scaling calibration. |
| [NI-DAQmx](https://nidaqmx-python.readthedocs.io/en/latest/) | optional | DAQ SDK | guided | Enumerate devices and acquire one bounded input trace using an approved sample rate. |
| [DigiKey](https://developer.digikey.com/products/product-information-v4) | optional | Parts catalog API | guided | Look up an identified manufacturer part and timestamp availability, currency, package and MOQ. |

## Runtime

| Interface | Entry | Surface | Support | First acceptance check |
|---|---|---|---|---|
| [ROS 2 rclpy / rclcpp](https://github.com/ros2/ros2_documentation) | beginner | Middleware SDK | guided | Inspect a simulated talker topic and message type in an isolated ROS domain. |
| [URDF and Xacro](https://github.com/ros/xacro) | beginner | Description format and CLI | guided | Expand a sample model and inspect its root link, joint limits, and units. |
| [tf2](https://github.com/ros2/geometry2) | beginner | Transform library | guided | Resolve one timestamped camera-to-base transform in replay. |
| [rosbag2](https://github.com/ros2/rosbag2) | beginner | Recorder and replay CLI | guided | Inspect topic counts and timestamps in an offline bag before isolated replay. |
| [ros2_control](https://control.ros.org/jazzy/index.html) | lab | Controller interfaces | guided | List mock hardware interfaces; inspect claimed interfaces without enabling a physical controller. |
| [MoveIt 2](https://moveit.picknik.ai/main/index.html) | lab | Planning SDK | guided | Plan a pose on the matching demo configuration and inspect the planned trajectory. |
| [Nav2](https://docs.nav2.org/) | lab | ROS actions and services | guided | Plan a route on a stored map in simulation and inspect goal result and path frames. |
| [micro-ROS](https://github.com/micro-ROS/micro_ros_setup) | lab | Embedded client | guided | Check a sample board heartbeat through its matching agent and transport. |
| [SLAM Toolbox](https://github.com/SteveMacenski/slam_toolbox) | lab | Mapping services | guided | Inspect a saved map and record map ID, scale and origin. |

## Simulation

| Interface | Entry | Surface | Support | First acceptance check |
|---|---|---|---|---|
| [Gazebo Sim](https://gazebosim.org/docs/harmonic/) | beginner | Simulator and transport | guided | Load a world headless and inspect simulated clock and model state. |
| [Webots](https://cyberbotics.com/doc/reference/index) | beginner | Controller API | guided | Step a bundled world and read one simulated sensor on a fixed time step. |
| [MuJoCo](https://mujoco.readthedocs.io/en/stable/) | lab | Physics SDK | guided | Load a toy MJCF model and compare position after a fixed number of steps. |
| [NVIDIA Isaac Sim](https://docs.isaacsim.omniverse.nvidia.com/latest/index.html) | expert | Simulation SDK | guided | Record driver and GPU compatibility and read a synthetic camera from a sample stage. |
| [Isaac Lab](https://isaac-sim.github.io/IsaacLab/main/) | expert | Learning environments | guided | Run the smallest supported environment with a fixed seed and record task and simulator versions. |
| [Microduck](https://github.com/pollen-robotics/microduck) | optional | Small biped simulator | guided | Start one simulated duck from the checkout using scripts/duck-sim. |
| [OOMWOO](https://github.com/makerspet/oomwoo) | optional | Vacuum coverage simulation | guided | Load a fixed floor plan and record the start pose and reachable floor area. |

## Perception

| Interface | Entry | Surface | Support | First acceptance check |
|---|---|---|---|---|
| [OpenCV](https://docs.opencv.org/4.x/) | beginner | Vision SDK | guided | Load a saved calibration image; report shape, lens model and reprojection error. |
| [AprilTag](https://github.com/AprilRobotics/apriltag) | beginner | Fiducial detector | guided | Decode one known tag; verify tag family and measured side length before pose estimation. |
| [RealSense SDK](https://dev.realsenseai.com/docs/) | lab | Depth camera SDK | guided | Read stream profiles or a recorded depth frame; record depth scale, intrinsics and firmware. |
| [Luxonis DepthAI](https://docs.luxonis.com/software-v3/depthai/) | optional | Device SDK | guided | Inspect a saved or attached camera stream and its board calibration at the pinned SDK generation. |
| [Ouster SDK](https://docs.ouster.com/sdk-docs/) | optional | Lidar SDK | guided | Open a recorded scan and metadata; verify coordinate frame and timestamp mode. |
| [Open3D](https://www.open3d.org/docs/release/) | lab | Point cloud SDK | guided | Read a saved cloud, check scale and report point count and bounds. |
| [DIGIT tactile sensor](https://github.com/facebookresearch/digit-interface) | lab | Tactile camera SDK | guided | Open a recorded contact frame or read an identified sensor; compare contact baseline before and after a pad change. |
| [LingBot-Map](https://github.com/Robbyant/lingbot-map) | optional | Streaming visual reconstruction | guided | Order the frames of one short clip and check for gaps, duplicate timestamps and camera changes. |

## Hardware

| Interface | Entry | Surface | Support | First acceptance check |
|---|---|---|---|---|
| [pySerial](https://pyserial.readthedocs.io/en/latest/) | beginner | Serial transport | guided | List local ports; map the device by stable identity before opening it. |
| [DYNAMIXEL SDK](https://emanual.robotis.com/docs/en/software/dynamixel/dynamixel_sdk/overview/) | lab | Servo bus SDK | guided | Read model and firmware from one known servo using its configured protocol; keep torque disabled. |
| [SocketCAN](https://docs.kernel.org/networking/can.html) | lab | Linux CAN interface | guided | Inspect a recorded trace or virtual CAN interface for known frame IDs. |
| [python-can](https://python-can.readthedocs.io/en/stable/) | lab | CAN SDK | guided | Read a saved CAN log and compare timestamps without transmitting frames. |
| [PyModbus](https://pymodbus.readthedocs.io/en/latest/) | optional | Fieldbus SDK | guided | Read a documented input register from a simulator; verify unit ID and byte order. |
| [open62541](https://github.com/open62541/open62541) | expert | OPC UA SDK | guided | Browse the approved test namespace and read one typed variable with its source timestamp. |
| [SOEM](https://github.com/OpenEtherCATsociety/SOEM) | expert | EtherCAT master SDK | guided | Inspect a captured bus topology or ESI metadata; check revision against the inventory. |
| [Universal Robots RTDE](https://docs.universal-robots.com/tutorials/communication-protocol-tutorials/rtde-guide.html) | expert | Industrial controller interface | guided | Select an output-only recipe on an approved controller or simulator and compare controller timestamps. |
| [ABB Robot Web Services](https://robotwebservices.robotics.abb.com/) | expert | Controller HTTP | guided | Read controller system information from a virtual controller with a read-only account. |
| [Franka libfranka](https://github.com/frankarobotics/libfranka) | expert | Robot SDK | guided | Check the robot and library compatibility matrix and inspect example state offline. |
| [Raspberry Pi GPIO Zero](https://gpiozero.readthedocs.io/en/stable/) | beginner | GPIO device library | guided | Read a mock button with the mock pin factory before selecting a board. |
| [Zephyr](https://docs.zephyrproject.org/latest/) | expert | Embedded RTOS and drivers | guided | Build the matching board sample on native simulation and inspect devicetree bindings before flashing. |
| [reBot DevArm](https://github.com/Seeed-Projects/reBot-DevArm) | optional | Tabletop arm model | guided | Load the arm description and inspect its links, actuated joints and declared limits. The source loader does this locally. |

## Learning

| Interface | Entry | Surface | Support | First acceptance check |
|---|---|---|---|---|
| [Hugging Face LeRobot](https://huggingface.co/docs/lerobot/) | lab | Dataset and policy SDK | guided | Read one recorded episode; align video, actions, units, frame rate and robot ID. |
| [PyTorch](https://pytorch.org/docs/stable/index.html) | lab | Model framework | guided | Run one pinned model on a saved input and record CPU/GPU and output tolerances. |
| [ONNX Runtime](https://onnxruntime.ai/docs/) | expert | Inference runtime | guided | Run a saved model on a fixed tensor and compare output against its reference. |
| [BoTorch](https://botorch.org/docs/introduction) | expert | Experiment optimization | guided | Fit on synthetic gripper measurements and propose one bounded candidate with the baseline held out. |
| [Hugging Face Hub](https://huggingface.co/docs/huggingface_hub/) | optional | Model and data registry | guided | Resolve a permitted model or dataset to an immutable commit and record the license. |
| [SuperMimic](https://github.com/HybridRobotics/supermimic) | optional | Humanoid motion tracking | guided | Check that the reference motion and the G1 task agree on joint ordering, coordinates and sample rate. |
| [LingBot-VLA](https://github.com/Robbyant/lingbot-vla) | optional | Language-conditioned manipulation | guided | Compare the target dataset to the upstream example mapping for arm joints, grippers and camera names. Identify missing fields before adapting the policy. |
| [NVIDIA ASPIRE](https://github.com/NVlabs/ASPIRE) | optional | Robot skill debugging | guided | Read run.json, outcome.json and the trace for a failed episode. Locate the first observation or action that diverges before the failed grasp. |

## Data

| Interface | Entry | Surface | Support | First acceptance check |
|---|---|---|---|---|
| [MCAP](https://mcap.dev/guides) | beginner | Recording format and SDK | guided | Read a sample recording and inventory schemas, channels, time ranges and counts. |
| [Rerun](https://rerun.io/docs) | optional | Visualization SDK | guided | Open a local recording and align image, pose and force timelines. |
| [Foxglove](https://docs.foxglove.dev/docs) | optional | Visualization and data API | guided | Open a local MCAP; for a configured team account verify one selected recording metadata read. |
| [DVC](https://dvc.org/doc) | lab | Data versioning CLI | guided | Verify a fixture data hash against its lock file without pushing data. |
| [MLflow](https://mlflow.org/docs/latest/) | expert | Experiment tracking API | guided | Read a local experiment run and compare its artifact and model revision. |

## Operations

| Interface | Entry | Surface | Support | First acceptance check |
|---|---|---|---|---|
| [Open-RMF](https://github.com/open-rmf/rmf_ros2) | expert | Fleet adapter SDK | guided | Read simulated fleet state; map one robot name to a fleet and map revision. |
| [VDA 5050](https://github.com/VDA5050/VDA5050) | expert | Fleet message standard | guided | Validate a recorded state message against the pinned major version schema. |
| [Eclipse Paho MQTT](https://eclipse.dev/paho/) | lab | Messaging SDK | guided | Subscribe to a selected fixture topic with a read-only identity; check retained-message age. |
| [OpenTelemetry](https://opentelemetry.io/docs/) | lab | Telemetry API | guided | Export one synthetic trace to a local collector and confirm its run ID. |
| [Prometheus](https://prometheus.io/docs/prometheus/latest/querying/api/) | expert | Metrics HTTP API | guided | Query a known heartbeat metric and report last sample time and staleness. |
| [Mender](https://docs.mender.io/api/) | expert | Fleet update API | guided | Read sandbox device inventory and current software artifact; describe rollback using an inert target. |
| [GitHub Releases](https://docs.github.com/en/rest/releases/releases) | beginner | Repository REST | guided | Read a public upstream release and pin the reviewed tag to its exact commit. |
| [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) | expert | Interface description | guided | Compare the pinned provider contract with a candidate schema and enumerate breaking changes. |
| [chrony](https://chrony-project.org/documentation.html) | lab | Time synchronization CLI | guided | Read tracking and sources from the selected host; compare clock offset with the timing budget. |
| [SQLite](https://docs.python.org/3/library/sqlite3.html) | beginner | Local observation database | guided | Read a recorded object observation at two times; retain map revision, acquisition time and source. |
| [ROS distribution index](https://github.com/ros/rosdistro) | lab | Release metadata | guided | Match the ROS distribution and package release to the workstation lock before suggesting an upgrade. |

## Reference baseline

See [dated source checks](reference-reviews.json) for the initial public-source inventory. Record any provider migration or deprecation there with the affected capability and contract test. The canonical source link lives in catalog.json.
