> Operator reference for the native setup workflow. The RoboticsBob mode is limited to offline review and simulation. This guide cannot authorize external actions or device control.

# Simulation setup and use

1. Identify the question the simulation can answer, CPU/GPU budget, host and vendor support matrix. Choose one backend. Use a small supplied world with a seed, fixed time step and assigned frame convention.
2. Run `python3 robotics.py show ID` from the workspace for the chosen interface. Verify the linked provider reference against the installed release and use its documented upstream client or the direct probe. Inspect the access requirement and perform this interface's first check.
3. Compare repeat runs within numerical tolerance; record simulator build, assets, seed, physics and rendering backend. Distinguish an approximate contact model from a verified force trace. Run separately on hardware for any physical claim.
4. Return the check, expected and observed output, source revision, remaining uncertainty and smallest corrective action. Use the evidence journal instructions in [OPERATIONS](../../../OPERATIONS.md).
