> Operator reference for the native setup workflow. The RoboticsBob mode is limited to offline review and simulation. This guide cannot authorize external actions or device control.

# Perception setup and use

1. Load a known saved image, scan or contact sequence before opening hardware. Check pixel/depth units, stream modes, exposure, camera model and frame/time mapping.
2. Run `python3 robotics.py show ID` from the workspace for the chosen interface. Verify the linked provider reference against the installed release and use its documented upstream client or the direct probe. Inspect the access requirement and perform this interface's first check.
3. Measure error against an independent known target. Record raw sample, calibration revision, resolution and acquisition clock. A moved bracket or changed focus invalidates the affected extrinsic or intrinsic checks.
4. Return the check, expected and observed output, source revision, remaining uncertainty and smallest corrective action. Use the evidence journal instructions in [OPERATIONS](../../../OPERATIONS.md).
