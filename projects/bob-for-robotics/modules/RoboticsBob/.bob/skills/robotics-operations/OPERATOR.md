> Operator reference for the native setup workflow. The RoboticsBob mode is limited to offline review and simulation. This guide cannot authorize external actions or device control.

# Operations setup and use

1. Select the site, fleet, robot and operator role. Begin on recorded state, a simulator, or an authorized read-only endpoint. Check IDs, namespace, timestamps and data age.
2. Run `python3 robotics.py show ID` from the workspace for the chosen interface. Verify the linked provider reference against the installed release and use its documented upstream client or the direct probe. Inspect the access requirement and perform this interface's first check.
3. Apply the active site's operational freshness limit. Reconcile stale state, superseded calibration or a partial update before suggesting changes. Record rollback version and separate proposed, issued, acknowledged and independently verified actions.
4. Return the check, expected and observed output, source revision, remaining uncertainty and smallest corrective action. Use the evidence journal instructions in [OPERATIONS](../../../OPERATIONS.md).
