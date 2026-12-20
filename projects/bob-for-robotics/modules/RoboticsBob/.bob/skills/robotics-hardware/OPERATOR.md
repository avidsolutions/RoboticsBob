> Operator reference for the native setup workflow. The RoboticsBob mode is limited to offline review and simulation. This guide cannot authorize external actions or device control.

# Hardware setup and use

1. Identify the vendor model, firmware, stable device identity, transport and protocol revision. Use a recorded trace, virtual device or read-only device query first. A library installation establishes software presence.
2. Run `python3 robotics.py show ID` from the workspace for the chosen interface. Verify the linked provider reference against the installed release and use its documented upstream client or the direct probe. Inspect the access requirement and perform this interface's first check.
3. Inspect register sign, endianness, scale, units and sample rate. Keep real-time control in the vendor controller. Escalate bus writes, firmware or motion to the qualified operator with the site procedure and known recovery configuration.
4. Return the check, expected and observed output, source revision, remaining uncertainty and smallest corrective action. Use the evidence journal instructions in [OPERATIONS](../../../OPERATIONS.md).
