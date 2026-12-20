> Operator reference for the native setup workflow. The RoboticsBob mode is limited to offline review and simulation. This guide cannot authorize external actions or device control.

# Learning setup and use

1. Choose dataset and model by license, compatible observation/action schema, embodiment, units and compute budget. Pin revisions. Reserve holdout episodes by session or object before training.
2. Run `python3 robotics.py show ID` from the workspace for the chosen interface. Verify the linked provider reference against the installed release and use its documented upstream client or the direct probe. Inspect the access requirement and perform this interface's first check.
3. Check one episode or fixed inference result, then compare candidate and baseline on identical holdouts. Record schema, calibration, split, weights digest, hardware revision, seed, tolerance and inference latency.
4. Return the check, expected and observed output, source revision, remaining uncertainty and smallest corrective action. Use the evidence journal instructions in [OPERATIONS](../../../OPERATIONS.md).
