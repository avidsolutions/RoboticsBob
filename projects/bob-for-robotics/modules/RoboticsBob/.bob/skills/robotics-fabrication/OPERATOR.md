> Operator reference for the native setup workflow. The RoboticsBob mode is limited to offline review and simulation. This guide cannot authorize external actions or device control.

# Fabrication setup and use

1. Select printer, bridge or instrument by model and interface. Read capabilities first; match driver, channel type and expected range. Use an unloaded fixture or idle printer for setup.
2. Run `python3 robotics.py show ID` from the workspace for the chosen interface. Verify the linked provider reference against the installed release and use its documented upstream client or the direct probe. Inspect the access requirement and perform this interface's first check.
3. Separate intent, operator release, job ID, completion and actual measured output. If the response is lost, recover job state before a second submission. Track instrument calibration, print material, environmental conditions and source CAD revision.
4. Return the check, expected and observed output, source revision, remaining uncertainty and smallest corrective action. Use the evidence journal instructions in [OPERATIONS](../../../OPERATIONS.md).
