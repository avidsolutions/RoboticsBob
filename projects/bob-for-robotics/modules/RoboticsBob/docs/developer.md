# Develop, verify and release

Use a clean working copy and keep reports outside it. The original offline Python APIs remain available through partner.py, engine.py and robotics.py. The expanded package uses Python 3.12, the [platform lock](../requirements-macos-arm64.lock), native C++17, and a POSIX working directory. Review optional native tools before enabling them. Private inputs must never be packaged.

## Extend the application

- A new robot needs an explicit intent route, bounded schema, separate geometry, dynamics and calibration profile, parameter checks and independent acceptance tests. Return a concept if no actual twin is registered. The only full builder currently registered in workflow.py is PicoSCARA. Do not map other robot families to it.
- A stage declares a name, prerequisite keys, owner skill and goal in STAGES. Implement the dispatch using an imported function. Each adapter gets validated data and an empty output directory, returns a JSON-compatible summary, and raises on missing tools, malformed data, failed thresholds or incomplete evidence. No dynamic module names, plugin discovery from a project or free-form shell are needed.
- A new adapter must include supported versions, dependency and permission scope, data schema, timeouts or finite work bound, error contract, representative tests and known limitations. Add evidence to tools/audit.py and regenerate the CSV. Include the new dependencies in workflow.software and the lock. Keep high-risk or hardware execution separate from the assistant.
- Protect reproducibility by pinning absolute geometry, units, seed, sampling and review budgets. Include a failure case and a cross-layer check. Do not change old targets to make a test pass. Add new tests under rb_tests without an __init__.py, to keep the original discovery set distinct.

## Commands

```sh
python -B tools/check.py ../review
python -B -m rb_tests.test_sim_sensitivity > ../sensitivity.json
python -B -m rb.navigation ../aisle
python -B -m rb rl ../alignment
python -B -m rb demo ../demo
python -B -m rb verify ../demo
python -B -m rb.hardware discover
```

The test ledger records the case identifier, expected assertion or test description, actual outcome and status. The identifier points to the code containing the exact assertions. The root, tests, lab and rb_tests suites cover original diagnostics, native helpers, CLI and MCP parity, and platform behavior. Evidence includes the 1 mm joint-limit HOLD and 15 case checks. Trial planning generates the 18 unobserved cases. It does not query a model. See [TRIALS.md](../TRIALS.md) for the paired protocol. Separate checks are documented in the mechanical, learning, simulation and controls guides.

## State and failure handling

The runner creates a fresh directory under the current account. It obtains an exclusive directory lock before advancing. Each stage executes inside a temporary subdirectory, commits by rename, and checkpoints a digest chain in state.json. The metadata includes source and library versions, stage dependencies in code and the explicit parent revision. The journal records UTC stage events, including failed attempts. It is deliberately outside the stage hash chain. After an interruption an untracked destination blocks automatic reuse. Retain it for diagnosis, restore a known-good copy or begin a new revision. Hashes detect accidental drift. Independent attestation requires trusted signers.

A strict verify checks the package's runtime code, Python patch level, tracked Python libraries and all declared stage files. An unhealthy build emits HOLD and returns nonzero. A deliberate change belongs in a new directory. Give the operator the previous valid project's identity for rollback. A previous folder is never promoted to hardware.

## Remaining executable contracts

| Operation | Tested environment and inputs | Return, permission and failure boundary |
|---|---|---|
| Workflow, ledger and MCP | CPython 3.12.13, jsonschema 4.26.0, local spec or bounded JSON | Files under an external project or a pure tool reply. Session limits and input checks. No inbound network service |
| Original diagnostics and SQLite | CPython 3.12 stdlib. Five JSON routes and local journal records | CLI, MCP or SQLite status. Malformed data rejected. Use a private local database. tests/test_setup.py and lab/run.py |
| Artifact resolver | CPython 3.12, explicit reviewed repository revision or local checkout | Offline route selection by default. Optional human-only HTTPS source reads have an 8 s timeout and a 256 KiB bound. Digest mismatch is unverified. tests/test_task_routes.py |
| Existing cloud probes | Tripo REST v3 or Onshape document metadata, CPython 3.12 and an external scoped bearer credential | Read-only HTTPS, fixed host and ID validation, 12 s and 1 MiB cap. Missing identity, quota, schema or HTTP error stops the request. Mocked tests only. No live API version qualification |
| Signature checks | cryptography 51.0.1 and site-managed raw Ed25519 public keys | Offline report or signed-capture result. Errors and expired, incomplete or changed evidence fail closed. rb_tests/test_controls.py and test_platform.py |
| Local ML and perception | [Learning contract](learning.md) | CPU, bounded data, local outputs. No remote models or cloud calls |
| CAD, dynamics and electronics | [Mechanical](mechanical.md), [simulation](simulation.md) and [controls](controls.md) | Fixed native tool or finite local simulation. Each optional tool's own run is needed for a support claim |

## Release engineering

Work on a reviewed export without version control metadata or local profiles. After changes, inspect every staged file before rebuilding the inventory. Run `python -B tools/audit.py`, then `python -B tools/manifest.py`, then the tests. Create a deterministic archive with `python -B tools/archive.py ../candidate.zip`. The archiver rejects changed files. Compare a second archive and rerun the tests from a clean extraction. Generated CAD timestamps are normalized. Event UTC times and measurement noise can differ across machines. Reproduce numerical thresholds and verify inputs on every new platform.

The included GitHub Actions workflow tests a clean source export and saves a digital candidate only. It has not run on a remote CI service. Publication, cloud access and physical deployment are outside the workflow. The original GitHub project generates personal packages from a family-wide generator. This standalone derivative is distributed separately and will not be regenerated by that upstream pipeline without an explicit integration change.
