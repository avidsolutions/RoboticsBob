"""Plan first-shift checks in a fresh TAF Core 0.1.0 store. Never run a package command."""

import os
import sys

# Import dependencies from the operator's environment, never from day_one/.
if __name__ == "__main__":
    root_path = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    sys.path[:] = [
        p for p in sys.path if p and os.path.commonpath((root_path, os.path.realpath(p))) != root_path
    ]
    sys.dont_write_bytecode = True

import hashlib
import json
import re
import stat
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
ROLE = "day_one/role.json"
MANIFEST = "RELEASE-SHA256SUMS"
FIELDS = (
    "slug",
    "title",
    "role",
    "task",
    "missing",
    "exception_drill",
    "acceptance_evidence",
    "reviewer",
    "anchor",
    "command",
)
LIMIT = "Local inventory only. No performance, access, authority or connected result was verified."


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON field in role.json.")
    return obj


def inventory():
    """Hash the actual tree first. Untrusted manifest and role names are never opened."""
    actual, copied = {}, {}

    def stop(error):
        raise error

    for base, dirs, files, directory in os.fwalk(PROJECT, onerror=stop, follow_symlinks=False):
        for child in dirs:
            info = os.stat(child, dir_fd=directory, follow_symlinks=False)
            require(stat.S_ISDIR(info.st_mode), "Remove symlinks and extract a clean package.")
        for child in files:
            name = (Path(base) / child).relative_to(PROJECT).as_posix()
            info = os.stat(child, dir_fd=directory, follow_symlinks=False)
            require(stat.S_ISREG(info.st_mode), f"Expected a regular file at {name}.")
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(child, flags, dir_fd=directory), "rb") as stream:
                require(os.path.samestat(info, os.fstat(stream.fileno())), f"File changed at {name}.")
                if name in (ROLE, MANIFEST):
                    data = stream.read(8_388_609)
                    require(len(data) <= 8_388_608, f"Oversized metadata at {name}.")
                    copied[name] = data
                    actual[name] = hashlib.sha256(data).hexdigest()
                else:
                    actual[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    require({MANIFEST, ROLE, "day_one/assess.py"} <= actual.keys(), "Incomplete first-shift package.")
    digest = actual.pop(MANIFEST)
    expected = {}
    for line in copied[MANIFEST].decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        require(match, f"Malformed {MANIFEST}.")
        value, name = match.groups()
        require(name not in expected, f"Duplicate release entry at {name}.")
        expected[name] = value
    for name in sorted(actual.keys() | expected.keys()):
        require(
            actual.get(name) == expected.get(name), f"Release mismatch at {name}. Use a clean extraction."
        )
    role = json.loads(copied[ROLE].decode("utf-8"), object_pairs_hook=unique)
    require(
        isinstance(role, dict) and all(isinstance(role.get(k), str) and role[k].strip() for k in FIELDS),
        "Missing or invalid first-shift field.",
    )
    require(re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", role["slug"]), "Invalid project slug.")
    require(role["anchor"] in actual, "Anchor must be a listed package file.")
    receipt = {
        "slug": role["slug"],
        "release_sha256": digest,
        "files": len(actual),
        "role_sha256": actual[ROLE],
        "anchor": role["anchor"],
        "anchor_sha256": actual[role["anchor"]],
        "limits": LIMIT,
    }
    return (
        role,
        {"role.json": copied[ROLE], "release.json": (json.dumps(receipt, indent=2) + "\n").encode()},
        digest,
    )


def new_store(folder, files):
    from taf.core import Store, initialize, repo

    require(folder.name not in ("", ".", ".."), "Choose a new directory name.")
    parent = folder.parent.resolve(strict=True)
    require(
        not any(p.samefile(PROJECT) for p in (parent, *parent.parents)),
        "Place the new assessment outside the package.",
    )
    dest = parent / folder.name
    require(
        not any(
            k in os.environ
            for k in (
                "GIT_DIR",
                "GIT_WORK_TREE",
                "GIT_INDEX_FILE",
                "GIT_COMMON_DIR",
                "GIT_OBJECT_DIRECTORY",
            )
        ),
        "Unset redirected Git paths first.",
    )
    # Isolate this CLI process from hooks, templates, alternate stores and global ignore rules.
    for k in list(os.environ):
        if k.startswith("GIT_"):
            del os.environ[k]
    os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    os.environ["PATH"] = os.pathsep.join(
        p for p in os.get_exec_path() if os.path.isabs(p) and not Path(p).resolve().is_relative_to(PROJECT)
    )
    dest.mkdir(mode=0o700, exist_ok=False)
    subprocess.run(["git", "init", "--quiet", "--template="], cwd=dest, check=True)
    root, gitdir = repo(dest)
    require(root == dest and gitdir == dest / ".git", "Unexpected repository location.")
    for name, contents in {".gitignore": b".taf/\n", **files}.items():
        with (root / name).open("xb") as out:
            out.write(contents)
    result = initialize(root, gitdir)
    require(result.get("baseline_complete"), "Incomplete local baseline.")
    _, scope, baseline = result["record_refs"]
    return Store(root), scope, baseline


def assess(folder):
    try:
        from taf import __version__, graph, readiness, records
        from taf.core import now
    except ImportError as exc:
        raise ValueError(
            "Set PYTHONPATH to the trusted TAF Core 0.1.0 src folder. Use POSIX Python 3.12."
        ) from exc

    require(__version__ == "0.1.0", "Use TAF Core 0.1.0, revision ae8f3ac.")
    role, files, digest = inventory()
    store, scope, baseline = new_store(folder, files)
    title = f"{role['title']} · {role['role']}"
    steps = {
        "access": f"Confirm the permitted workspace and read scope for {role['anchor']}. Record the authorized role.",
        "normal": f"Observe the operator performing the task. {role['task']} Retain the actual output and source revision.",
        "exception": f"{role['exception_drill']}. Compare the result with this criterion. {role['acceptance_evidence']}.",
        "recovery": f"Pause on missing evidence. Obtain or resolve this item before a controlled retry. {role['missing']}. Compare both results.",
        "handoff": f"Request a dated decision from the {role['reviewer']} covering the evidence, limitations and next owner.",
    }

    def add(kind_name, label, **values):
        return records.add(
            store,
            dict(
                type=kind_name,
                title=label,
                metadata={"slug": role["slug"], "release_sha256": digest},
                **values,
            ),
        )["id"]

    def activate(rid, status="active", **fields):
        rec = store.read(rid)
        if fields:
            rec = records.update(store, rid, dict(rec, **fields), rec["record_version"])
        records.transition(
            store, rid, status, "Local planning scope. Qualification outstanding.", rec["record_version"]
        )

    use = add(
        "use_case",
        title,
        actor=role["role"],
        goal=role["task"],
        entry_points=[role["command"]],
        preconditions=[steps["access"]],
        expected_outcomes=[role["acceptance_evidence"]],
        acceptance_criteria=list(steps.values()),
        failure_recovery=[{"condition": role["missing"], "expected_behavior": steps["recovery"]}],
        capability_refs=[],
    )
    targets = {}
    for key, step in steps.items():
        target = add(
            "requirement",
            f"{title} · {key}",
            statement=step,
            origin={
                "kind": "operational_constraint",
                "description": "First-shift qualification plan",
                "reference": "role.json",
            },
            use_case_refs=[use],
            acceptance_criteria=[step],
        )
        activate(target)
        targets[key] = target
    cap = add(
        "capability",
        title,
        purpose=role["task"],
        use_case_refs=[use],
        requirement_refs=list(targets.values()),
        asset_refs=[],
        gap_reason=f"Independent operator evidence still required. {role['missing']}.",
        contract={
            "inputs": [role["anchor"]],
            "outputs": [role["acceptance_evidence"]],
            "behavior": [steps["normal"], steps["handoff"]],
            "failure_behavior": [steps["exception"], steps["recovery"]],
        },
    )
    assets, evidence = [], {}
    for name, data in files.items():
        loc = {"kind": "repository_path", "path": name}
        asset = add(
            "asset",
            name,
            kind="document",
            purpose="Local reference for first-shift planning",
            location=loc,
            capability_refs=[cap],
            contract={"side_effects": ["None"]},
        )
        activate(asset)
        assets.append(asset)
        evidence[name] = add(
            "evidence",
            name,
            kind="inventory",
            description="Release inventory input",
            captured_by="day_one/assess.py",
            location=loc,
            limitations=[LIMIT],
            digest={"algorithm": "sha256", "value": hashlib.sha256(data).hexdigest()},
            capture_context={"environment": "local", "baseline_ref": baseline, "observed_at": now()},
        )
    activate(cap, "partial", asset_refs=assets)
    activate(use, capability_refs=[cap])
    activate(
        scope,
        title=title,
        objective=role["task"],
        purpose_kind="use_case_assessment",
        target_environments=["local"],
        included_use_cases=[use],
        required_gates=[{"key": k, "target_ref": v} for k, v in targets.items()],
    )
    result = readiness.assess(store, graph.capture_snapshot(store), scope, baseline, "local")
    check = records.validate(store, freshness=True)
    verified = {row["record_id"] for row in check["evidence_integrity"] if row["integrity"] == "verified"}
    require(verified == set(evidence.values()), "TAF could not verify both local references.")
    report = result["assessment"]
    gates = {
        g["key"].removeprefix("required/"): g for g in report["gates"] if g["key"].startswith("required/")
    }
    require(
        check["domain_result"] == "valid"
        and result["domain_result"] == "no_go"
        and steps.keys() == gates.keys()
        and all(gates[k]["state"] == "not_run" and gates[k]["target_id"] == targets[k] for k in steps)
        and not {"MODEL_INVALID", "WORKTREE_CHANGED_OR_UNKNOWN"}.intersection(report["blockers"]),
        "Unexpected assessment. Inspect the local TAF records before continuing.",
    )
    return {
        "taf_version": __version__,
        "slug": role["slug"],
        "role": role["role"],
        "scope": scope,
        "baseline": baseline,
        "assessment": report["id"],
        "release_sha256": digest,
        "evidence": evidence,
        "validation": check["domain_result"],
        "readiness": result["domain_result"],
        "blockers": report["blockers"],
        "limits": LIMIT,
        "gates": {
            k: {"requirement": targets[k], "state": gates[k]["state"], "next_step": steps[k]} for k in steps
        },
        "next_action": "Document the actual operator journey, resolve the capability gap and verify recovery before reassessment.",
    }


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 2, "Usage: python3.12 -B day_one/assess.py NEW_DIRECTORY")
        result = assess(Path(sys.argv[1]))
    except Exception as exc:  # noqa: BLE001 - CLI errors must never look like a valid no-go.
        print(json.dumps({"error": str(exc), "readiness": "unassessed"}))
        sys.exit(2)
    print(json.dumps(result, indent=2))
    sys.exit(1)
