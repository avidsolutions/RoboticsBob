"""Offline review of an immutable simulated handoff by three external key holders."""

from __future__ import annotations
import argparse, json, time
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
from .common import canonical, require, read
from . import workflow as w

ROLES = ("simulation_engineer", "safety_reviewer", "operator")
PREFIX = b"roboticsbob/handoff/v1\0"


def request(state: dict, expiry: int):
    require(
        state["done"] == w.ORDER and state["gates"] == w.BLOCKED,
        "requires a measured simulation revision",
    )
    return {
        "revision": state["head"],
        "project": state["project"],
        "scope": "simulation-report-only",
        "valid_until": expiry,
        "physical": False,
    }


def message(req, role):
    return PREFIX + canonical({"role": role, "request": req})


def check(state, trust, review, now):
    require(
        set(trust) == set(ROLES)
        and set(review) == {"request", "signatures"}
        and set(review["signatures"]) == set(ROLES),
        "three independent review roles required",
    )
    keys = {role: bytes.fromhex(key) for role, key in trust.items()}
    require(len(set(keys.values())) == 3, "key reuse across roles")
    req = review["request"]
    expiry = req["valid_until"]
    require(
        type(expiry) is int
        and now < expiry <= now + 86400
        and canonical(req) == canonical(request(state, expiry)),
        "expired, unexpected or different revision",
    )
    for role in ROLES:
        key = Ed25519PublicKey.from_public_bytes(keys[role])
        try:
            key.verify(bytes.fromhex(review["signatures"][role]), message(req, role))
        except InvalidSignature as e:
            raise ValueError("invalid review signature") from e
    return {
        "verified_report": state["head"],
        "roles": list(ROLES),
        "physical_authority": False,
        "pilot": "HOLD",
        "production": "HOLD",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project", type=Path)
    p.add_argument("--trust", type=Path)
    p.add_argument("--review", type=Path)
    a = p.parse_args()
    now = int(time.time())
    state = w.verify(a.project)
    if not a.trust and not a.review:
        print(json.dumps(request(state, now + 3600), indent=2))
    elif a.trust and a.review:
        try:
            print(
                json.dumps(check(state, read(a.trust), read(a.review), now), indent=2)
            )
        except (ValueError, TypeError, KeyError, OSError):
            p.error("HOLD: invalid or incomplete approvals")
    else:
        p.error("supply both a site trust file and review, or neither")
