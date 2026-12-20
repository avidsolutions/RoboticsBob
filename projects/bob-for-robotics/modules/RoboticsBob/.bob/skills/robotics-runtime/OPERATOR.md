> Operator reference for the native setup workflow. The RoboticsBob mode is limited to offline review and simulation. This guide cannot authorize external actions or device control.

# Runtime setup and use

1. Identify the installed ROS distribution, OS, DDS implementation and robot model. Keep the vendor-supported pair. Use a separate ROS domain during replay. Inspect nodes, topics, types, QoS, clocks, namespaces and frame names.
2. Run `python3 robotics.py show ID` from the workspace for the chosen interface. Verify the linked provider reference against the installed release and use its documented upstream client or the direct probe. Inspect the access requirement and perform this interface's first check.
3. Start with one static transform or mock controller. Inspect a plan or recorded state. Give a real controller its own qualified hardware profile. Record launch configuration, TF tree and version, QoS and bag interval.
4. Return the check, expected and observed output, source revision, remaining uncertainty and smallest corrective action. Use the evidence journal instructions in [OPERATIONS](../../../OPERATIONS.md).
