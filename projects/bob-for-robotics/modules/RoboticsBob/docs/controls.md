# PicoSCARA electronics, firmware and telemetry

The verified path runs without actuators. Four joint positions flow from a simulated arm through a 10-bit sensor model, the actual C++ monitor source compiled against a host test harness, a framed serial record and a calibrated diagnostic comparison. Separate tests inject an open interlock mirror and a supply failure. A second build compiles the sketch for the Arduino Uno R3. The code has no flash, motor, enable, brake or safety-reset endpoint.

## Reproduce the checks

From the project root, use the documented Python 3.12 environment including cryptography and a system C++17 compiler.

```sh
python -B -m unittest discover -s rb_tests -p 'test_controls.py' -v
python -B -m rb.hardware discover
```

Discovery lists candidate USB serial character device names on macOS and Linux. It opens no device and makes no identity claim. An empty list may also mean a non-USB connection, an unsupported naming scheme or missing permissions.

The lifecycle builder calls `rb.controls.build(spec, directory)` followed by `attach_urdf(directory, simulation_urdf)`. The latter verifies the model against the exact geometry, packages it and checks sibling `telemetry.csv` if present. The output directory must be fresh. Regenerate the entire stage after a failed build. Model, monitor and electronics are tied to the four named axes in the simulation.

| Generated file | What to inspect |
| --- | --- |
| `monitor.json` | Geometry, units, limits, sampling rate, diagnostic pins, proposed CAN IDs and allocation assumptions. Digest covers the exact file. |
| `harness.csv`, `wiring.svg` | One-to-one J1/J2 harness, logic and sensor supply, independent actuation boundary. |
| `monitor.kicad_pcb`, `board-test.json` | Passive 30 × 30 mm connector coupon, two 1×8 headers, 2.54 mm pitch. Restricted readback checks 16 pads, endpoint coordinates, net assignment and eight equal-length traces. |
| `monitor/monitor.ino`, `host/` | Arduino firmware and a deterministic HAL compiled by Clang or GCC. |
| `monitor-test.json`, `fixture.txt` | Six synthetic samples with fault indices 4 and 5. |
| `simulated-adc.json` | Full simulated trajectory quantized into ADC counts, passed through the host sketch, decoded and compared in SI units. The ideal ADC model includes no electrical noise. |
| `ros_ws/`, `ACCEPTANCE.md` | ROS mock workspace and a separate, initially blocked physical review record. |

## Electrical boundary

The monitor uses a separately isolated USB supply and independent position transducers. The harness routes excitation and return, four analog wipers and two isolated, normally closed, low-true auxiliary contacts. A closed contact reads low and becomes a diagnostic one on the wire. An open circuit reads high and becomes zero. Keep all active signals within the separately reviewed sensor-domain input ratings. The contacts report state only. They cannot implement a stop. The passive coupon supplies no filtering, surge protection, level shifting, galvanic isolation, safety logic or drive power. Confirm the [Uno R3 board revision, pinout and electrical specifications](https://docs.arduino.cc/hardware/uno-rev3/) against the selected inputs before using the schematic.

The provisional drive domain allocates four closed-loop 12 V CANopen stages up to 1 A each, including lift retention, and a separate limited 6 A supply. These are design targets for component selection. Verify stall, regenerative, transient, thermal, connector, protective-device and brake requirements independently. The exact drives, position sensors, protection, wiring and controller must be selected and qualified by site engineering. A site-owned controller must supervise independent travel and speed limits, load retention, interlocks, emergency stop, explicit operator permission and safe recovery. The project receives observations only. See the [physical acceptance worksheet](../rb/controls_assets/ACCEPTANCE.md).

## Tool contracts

**Host simulation.** The builder invokes only `/usr/bin/clang++` or `/usr/bin/g++` with C++17 on the packaged host harness in a temporary folder. No command originates from the robot objective. Compiler failures, timeouts, malformed records or mismatched fault indices fail the stage. Regression checks exercise the ADC conversion and serial framing. They do not model actual I/O timing.

**Arduino AVR.** For a verified, developer-owned toolchain directory containing `arduino-cli`, `arduino-cli.yaml` and the already installed AVR core, run the following only from a trusted terminal. The exact version pair is CLI 1.4.1 and `arduino:avr@1.8.6`. See the [CLI compile reference](https://arduino.github.io/arduino-cli/1.4/commands/arduino-cli_compile/). The toolchain, configuration, libraries and platform hooks are trusted executable dependencies. Keep them outside user-controlled project inputs. This developer command is separate from Bob and the gateway.

```sh
python -B -m rb.controls compile --toolchain /trusted/avr-tools --out avr-build
```

This compiles the fixed sketch for `arduino:avr:uno` into a private temporary folder, checks Intel HEX record checksums, contiguous offsets, terminator and flash size, then emits only `monitor.ino.hex` and `build.json` into a new directory. Two local builds produced the same 3,842-byte flash image. No upload ran. A failing compiler, mismatched core or invalid image causes an error. ESP32, STM32 and Raspberry Pi are outside this monitor target.

**KiCad.** The layout uses the [KiCad PCB file format](https://dev-docs.kicad.org/en/file-formats/sexpr-pcb/). Run `python -B -m rb.controls drc --out board-review` on a host with the [KiCad 9 command line](https://docs.kicad.org/9.0/en/cli/cli.html) at its system Linux or macOS application location. The adapter regenerates just this coupon and requests JSON error-level DRC. Missing tools, unsupported versions, violations, unconnected items or invalid reports fail. The layout and independent topology check were generated locally. KiCad parsing and DRC remain unverified here. A human must review the proposed board against the actual connector datasheets, schematic, fabrication stackup and electrical rules. No fabrication was initiated.

**ROS 2 Jazzy.** Use a disposable, network-isolated Ubuntu 24.04 host with no robot connections or competing ROS processes. Source the trusted Jazzy installation. Install colcon, ament_cmake, rclpy, robot_state_publisher, sensor_msgs, ros2_control and ros2_controllers locally. From the generated `ros_ws` directory, run the following smoke test.

```sh
colcon build --packages-select picoscara_mock
. install/setup.sh
export ROS_DOMAIN_ID=87
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
ros2 launch picoscara_mock mock.launch.py
```

The local domain setting reduces accidental discovery. Use host isolation separately. The [Jazzy mock hardware](https://control.ros.org/jazzy/doc/ros2_control/hardware_interface/doc/mock_components_userdoc.html) and [controller manager](https://control.ros.org/jazzy/doc/ros2_control/controller_manager/doc/userdoc.html) should expose four position interfaces and two mimic jaw states. The launch description checks the generated model digest and exact plugin name. The state broadcaster should be active. The simulation trajectory controller must remain inactive. Observe the read-only subscriber for fresh bounded positions. Missing, stale, duplicated or invalid data lead to HOLD. Stop the smoke test on any discrepancy. No runtime claim follows from static checks. The ROS client and colcon were unavailable here. The manifest has placeholder ownership and licensing for local testing pending owner review.

## Independent gateway contract

Run this read-only command on evidence exported by the authorized site's independent gateway. Keep sensitive device identifiers, raw recordings, private keys and trust administration outside Bob. Use a local alias and an administrator-controlled, separately provisioned trust file. The gateway signs the exact capture bytes. It must establish device identity, image, measurements, timestamps and provenance independently. The monitor has no secure element. A signed observation authenticates the gateway report only.

```sh
python -B -m rb.hardware review --trust /site/pins.json \
  --capture capture.json --signature capture.sig --reference telemetry.csv
```

The signature is 64 raw Ed25519 bytes over ASCII `roboticsbob/picoscara/telemetry/v1`, one NUL byte, then the original UTF-8 JSON bytes. Use a separate gateway key per device. Retain private keys at the site. The 4 KiB trust object has exactly `device`, `key_hex` (32-byte public key in lowercase hexadecimal), `firmware_sha256` (HEX file digest), `configuration_sha256` (monitor JSON digest) and `calibration_sha256`. Compute the latter over the JSON object containing just `calibrated_ms` and `calibration`, sorted keys, decimal integers and compact separators. All digests are lowercase hexadecimal. Revoke the trust record after a configuration change or suspected key compromise. Supplying a new trust file is an administrator action. No bundled key grants trust.

A capture is one strict JSON object of at most 512 KiB. No undeclared fields or duplicate keys are accepted. See [the synthetic fixture and negative tests](../rb_tests/test_controls.py) for executable examples.

| Field | Contract |
| --- | --- |
| `schema`, `run`, `device` | Use `picoscara.capture/1`, a unique local run alias and the pinned device alias. |
| `firmware_sha256`, `configuration_sha256` | Exact pinned versions. |
| `captured_ms`, `calibrated_ms` | Last sample and prior calibration in UTC Unix milliseconds. The review window is 120 seconds and the calibration window 24 hours. Shorten them for stricter sites. |
| `calibration` | Object keyed by shoulder, elbow, lift and gripper with three integer gauge readings per axis. See the worksheet for positions and tolerances. |
| `frames` | Array of 3–3,000 ASCII monitor lines without line endings. No gaps, resets, rollovers or step intervals outside 18–25 ms. |
| `can_heartbeats` | Last observed heartbeat per axis, keyed as above. Each entry contains `[age_ms,"701#05"]` with IDs 701 through 704 respectively in hexadecimal, age 0–250 ms and [CANopen operational state](https://canopen.readthedocs.io/en/stable/nmt.html). This checks the last NMT message only. A bus state does not establish drive readiness. |
| `reference_sha256` | Exact 50 Hz simulation CSV digest or null. Omit the reference option only for null. A paired run must start on the same acquisition trigger, with equal sample count and cumulative time skew at most 5 ms. |

Frames use `RB1,sequence,tick_ms,A0,A1,A2,A3,permit,supply*XXXX` at 115200 baud. Sequence and tick are unsigned 32-bit. Each ADC value is 0–1023. The trailing four uppercase hex characters encode CRC-16/CCITT-FALSE of the bytes before the asterisk. The checksum detects transmission errors. Gateway authentication is separate. Time, joint range, estimated speed and tracking comparisons are diagnostic. Velocity comparison allows one ADC count of quantization error. The synthetic tracking thresholds are 0.05 rad for each rotary joint and 1.5 mm for lift and jaw gap. Real limits require independent determination.

Exit zero indicates REVIEW of an observation. Exit two indicates HOLD. An invalid signature, stale timestamp, missing drive, sensor problem, diagnostic contact opening, limit issue or tracking failure requires investigation. Capture hashes identify replays. Within the freshness window, rereading a signed packet repeats a review and can never start or authorize an operation. Preserve failed records, isolate under site procedure, correct the source, then obtain fresh data. Motor commands, drive commissioning, real-time monitoring, hardware acceptance and release approval remain external.
