# Install and run the arm

The source ZIP contains a folder called `roboticsbob`. Keep the hidden `.bob` folder. Use a clean extraction for the inventory and IBM Bob trials. Store projects and environments next to the folder, not inside it. The example archive contains results that can be opened without installing anything.

## Prepare a development environment

The tested host was macOS on Apple silicon, CPython 3.12.13 and the system Clang C++17 compiler. The local runtime uses advisory directory locks on POSIX. Windows is unqualified. Linux with the system GCC C++17 compiler is a porting target. The original diagnostics still run with the Python standard library. Network access is required to install packages into a new environment. Core simulation needs no account, GPU, hardware or network after installation.

From the extracted project root in a POSIX shell with Python 3.12 and uv installed, run the following.

```sh
shasum -a 256 -c SHA256SUMS
uv venv --python 3.12 ../rb-env
uv pip sync --python ../rb-env/bin/python requirements-macos-arm64.lock
source ../rb-env/bin/activate
python -B partner.py doctor
python -B -m rb plan "Design a tabletop arm with a gripper to pick and place a 10 g cube."
python -B -m rb demo ../PicoSCARA-demo
python -B -m rb verify ../PicoSCARA-demo
```

The lock captures the resolved Python packages on this platform. An exact host match also matters for numerical replay. `requirements.txt` lists direct dependencies for porting. Resolve and test a new lock on other targets. The optional Blender and Drake tools use separate environments. See [mechanical](mechanical.md) and [simulation](simulation.md). For a new extraction run the test suite in [developer.md](developer.md).

## Work in IBM Bob

1. Open the source folder itself. Verify the local environment in its terminal. Select **RoboticsBob** and use `/roboticsbob-plan`. Supply an objective such as “Design a tabletop arm to pick and place a 10 g cube.” The compiler accepts a limited English vocabulary and rejects unrecognized arm constraints. It has no arbitrary code or hardware mode.
2. Use `/roboticsbob-demo` for the fixed offline fixture, or `/roboticsbob-build` for a distinct design. Review proposed local commands. Use explicit argument vectors when passing untrusted data. Do not paste model output into a shell. Inspect the assumed fields in spec/requirements.json.
3. Use `/roboticsbob-policy` and `/roboticsbob-verify` for evidence. For sensor exports keep using `/roboticsbob-start`, `-match`, `-inspect`, `-trace`, `-reconcile`, `-compare` and `-handoff` with the roboticsbob prefix. See [LAB.md](../LAB.md).

The existing optional server exposes the five diagnostic tools. For eight read-only tools instead, run `python -B -m rb.bob --config`. Review the printed local interpreter and script and use this entry in a separate project profile if the client supports it. Keep automatic approvals empty. Configuration generation does not enable a server. The opt-in tools add concept planning, analytic reach and sequence preview. No file, shell, device or deployment operation is exposed over MCP. The original lab command tests the disabled default configuration. Preserve a clean copy for trials.

## Build a variation and inspect the candidate

Use an unused directory for every revision. These examples are fixed, trusted inputs.

```sh
python -B -m rb iterate ../short-arm "Model a tabletop arm with first link 115 mm and second link 95 mm to pick and place an 8 gram cube." --previous ../PicoSCARA-demo
python -B -m rb status ../short-arm
```

For a first custom build use `build` in place of `iterate` and omit the previous project. The table has fixed pick and place coordinates. Supported values are integer payloads from 1 to 20 g, upper pitch 110–130 mm, forearm pitch 90–110 mm and a 20 mm aligned cube. A value inside the input bounds can still fail the engineering checks. The architecture defaults to a 120/100 mm SCARA with a 10 g block. Other families stop at concept review.

The printed `head` at the bundle checkpoint binds the reviewed candidate. Inspect the drawings, limits, failure evidence and training report. In the following example replace REVISION with the full displayed digest, with no angle brackets. This is an explicit local simulation request only.

```sh
python -B -m rb run-sim ../short-arm --revision REVISION
python -B -m rb verify ../short-arm
```

Open `operation/replay.html` to inspect the measured simulation. The intended goal error is in `analysis/comparison.json`. A second dynamic run at a different pose is distinct from changing the model. The browser player reads precomputed trajectories only.

## Recovery

If a dependency is absent, restore the same verified environment. Run `python -B -m rb resume ../short-arm` to retry through the bundle. Reissue the explicit revision-bound request for the operation. `status` compares recorded artifact hashes without comparing the current host. `verify` also checks engine and runtime identities. Any source change, unknown stage directory, altered file, substituted link or unexpected approval claim stops the affected workflow. Preserve the directory for inspection and start a separate build when recovery cannot prove the original identity. Never edit a failed report to continue.
