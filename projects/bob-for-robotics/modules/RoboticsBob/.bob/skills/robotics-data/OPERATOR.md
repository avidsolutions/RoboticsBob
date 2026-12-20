> Operator reference for the native setup workflow. The RoboticsBob mode is limited to offline review and simulation. This guide cannot authorize external actions or device control.

# Data setup and use

1. Choose a shareable recorded fixture and read it locally. Check schemas, record counts, clock domains, missing messages and coverage. Distinguish collection time from ingest time.
2. Run `python3 robotics.py show ID` from the workspace for the chosen interface. Verify the linked provider reference against the installed release and use its documented upstream client or the direct probe. Inspect the access requirement and perform this interface's first check.
3. Retain immutable raw artifacts and content hashes. Derive metrics in a new version. Share a redacted sample only with authorization. An updated viewer or link is insufficient evidence of a changed recording.
4. Return the check, expected and observed output, source revision, remaining uncertainty and smallest corrective action. Use the evidence journal instructions in [OPERATIONS](../../../OPERATIONS.md).
