"""Validate review evidence for a named, supervised synthetic pilot. Never activate it."""

import argparse
import base64
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROLES = ("technical", "domain", "compliance")
CONTROLS = (
    "procurement",
    "federal_data",
    "student_records",
    "child_privacy",
    "accessibility",
    "physical_safety",
    "technical_exports",
    "code_data",
    "gdpr",
    "eu_ai_act",
    "sector",
)
FILES = ("trials.json", "technical.md", "domain.md", "compliance.md")
SCOPE = "supervised-synthetic-pilot"
NAMESPACE = "bob-partner-review-v1"


class Hold(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Hold(reason)


def read(path):
    require(
        path.is_file()
        and not path.is_symlink()
        and 0 < path.stat().st_size <= 4_000_000,
        "Missing or invalid evidence file: " + path.name,
    )
    return path.read_bytes()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    values = dict(pairs)
    require(len(values) == len(pairs), "Duplicate field.")
    return values


def decode(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def subject(root):
    raw = read(root / "SHA256SUMS")
    expected = {}
    for line in raw.decode().splitlines():
        checksum, name = line.split("  ", 1)
        require(name not in expected, "Repeated file in release inventory.")
        expected[name] = checksum
    actual = {}
    for path in root.rglob("*"):
        require(not path.is_symlink(), "Use a clean extraction without symlinks.")
        if path.parent == root / "reports" and path.suffix in (".json", ".md"):
            continue
        if path.is_file() and path != root / "SHA256SUMS":
            actual[path.relative_to(root).as_posix()] = digest(path.read_bytes())
    require(expected == actual, "Release changed. Review a fresh extraction.")
    meta = decode(read(root / "partner.json"))
    return {
        "partner": meta["id"],
        "version": meta["version"],
        "inventory_sha256": digest(raw),
        "scope": SCOPE,
    }


def template(identity):
    return dict(
        subject=identity,
        site="",
        author="",
        rollback_owner="",
        pilot_profile="",
        reviewed_on="",
        expires_on="",
        reviewers={role: {"id": "", "decision": "PENDING"} for role in ROLES},
        controls={
            k: {"decision": "UNRESOLVED", "reason": "", "owner": ""} for k in CONTROLS
        },
        evidence={name: "" for name in FILES},
        open_blockers=None,
    )


def identifier(s):
    return type(s) is str and re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", s)


def signatures(raw, packet, registry, folder):
    identities = {packet["author"]}
    keys = set()
    with tempfile.TemporaryDirectory() as temp:
        allowed = Path(temp) / "allowed"
        for role in ROLES:
            who = packet["reviewers"][role]
            name = who["id"]
            require(
                identifier(name) and name not in identities,
                "Author and all reviewers must be independent.",
            )
            identities.add(name)
            record = registry["reviewers"][role]
            require(
                record["id"] == name and who["decision"] == "ACCEPT",
                "Missing or unapproved " + role + " review.",
            )
            key = record["key"]
            require(
                re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/]+={0,2}", key),
                "Invalid public key.",
            )
            fingerprint = base64.b64decode(key.split()[1], validate=True)
            require(fingerprint not in keys, "Reviewers must use distinct keys.")
            keys.add(fingerprint)
            allowed.write_text(f"{name} {key}\n", encoding="utf-8")
            sig = Path(temp) / "signature"
            sig.write_bytes(read(folder / (role + ".sig")))
            result = subprocess.run(
                [
                    "ssh-keygen",
                    "-Y",
                    "verify",
                    "-f",
                    str(allowed),
                    "-I",
                    name,
                    "-n",
                    NAMESPACE,
                    "-s",
                    str(sig),
                ],
                input=raw,
                capture_output=True,
                timeout=10,
            )
            require(result.returncode == 0, "Signature check failed for " + role)


def validate(packet, identity, registry, today):
    require(
        set(packet) == set(template(identity))
        and packet["subject"] == identity == registry["subject"],
        "Wrong package, scope or inventory.",
    )
    for name in ("site", "author"):
        require(
            identifier(packet[name]) and packet[name] == registry[name],
            "Check site and author against the external registry.",
        )
    require(identifier(packet["rollback_owner"]), "Name a rollback owner.")
    require(
        packet["pilot_profile"] in ("baseline", "challenger"),
        "Select a tested pilot profile.",
    )
    require(
        re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,39}", packet["reviewers"]["domain"]["id"]),
        "Use a compatible domain reviewer alias.",
    )
    start = date.fromisoformat(packet["reviewed_on"])
    end = date.fromisoformat(packet["expires_on"])
    require(
        start <= today < end and end <= date.fromisoformat(registry["valid_until"]),
        "Future, expired or out-of-scope review.",
    )
    require(
        type(packet["open_blockers"]) is int and packet["open_blockers"] == 0,
        "Resolve blocking findings first.",
    )
    require(
        set(packet["reviewers"]) == set(ROLES)
        and set(packet["controls"]) == set(CONTROLS),
        "Missing review role or regulatory row.",
    )
    for name, decision in packet["controls"].items():
        require(
            decision["decision"] in ("COVERED", "EXCLUDED")
            and type(decision["reason"]) is str
            and decision["reason"].strip()
            and identifier(decision["owner"]),
            "Unresolved screening question: " + name,
        )


def run_check(folder, trust, root=ROOT):
    require(
        not folder.is_relative_to(root)
        and not trust.is_relative_to(folder)
        and not trust.is_relative_to(root),
        "Keep the independent registry separate from the packet and project.",
    )
    identity = subject(root)
    registry = decode(read(trust))
    raw = read(folder / "decision.json")
    packet = decode(raw)
    validate(packet, identity, registry, date.today())
    expected = {name: digest(read(folder / name)) for name in FILES}
    require(
        packet["evidence"] == expected,
        "Evidence digest mismatch. Reconcile and renew the review.",
    )
    notes = set()
    for role in ROLES:
        note = " ".join(read(folder / (role + ".md")).decode().casefold().split())
        require(
            len(note) >= 40 and note not in notes,
            "Supply a distinct review note for " + role,
        )
        notes.add(note)
    trial = decode(read(folder / "trials.json"))
    require(
        trial["reviewer"] == packet["reviewers"]["domain"]["id"],
        "The domain reviewer must have graded the trial.",
    )
    signatures(raw, packet, registry, folder)
    for argv in (["trials.py", "score", str(folder / "trials.json")], ["evaluate.py"]):
        result = subprocess.run(
            [sys.executable, "-B", *argv], cwd=root, capture_output=True, timeout=90
        )
        require(
            result.returncode == 0, "Model trial or deterministic evaluation failed."
        )
    require(
        subject(root) == identity
        and all(digest(read(folder / name)) == expected[name] for name in FILES),
        "Files changed during review.",
    )
    return identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("template")
    check = sub.add_parser("check")
    check.add_argument("packet", type=Path)
    check.add_argument("--trust", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "template":
            print(json.dumps(template(subject(ROOT)), indent=2))
        else:
            identity = run_check(args.packet.resolve(), args.trust.resolve())
            print(
                json.dumps(
                    dict(
                        subject=identity,
                        status="EVIDENCE_VERIFIED",
                        live_approved=False,
                    )
                )
            )
        return 0
    except (
        Hold,
        KeyError,
        ValueError,
        AttributeError,
        TypeError,
        OSError,
        subprocess.SubprocessError,
        RecursionError,
    ) as error:
        print(
            json.dumps(
                dict(
                    status="HOLD",
                    live_approved=False,
                    reason=str(error)
                    if isinstance(error, Hold)
                    else "Check the packet, trust registry, dates and OpenSSH installation.",
                )
            )
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
