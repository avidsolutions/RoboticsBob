"""CLI actions are bounded to simulations, evidence, investment calculations and local review."""

import argparse
import json
import sys
import time
from pathlib import Path

from rb.common import read

from .core import investment, verify_review
from .registry import lookup, proposal, verify_evidence
from .suite import MODES, run, verify


def main():
    p = argparse.ArgumentParser(prog="python -B -m enterprise")
    subs = p.add_subparsers(dest="action", required=True)
    for name in MODES:
        q = subs.add_parser(name)
        q.add_argument("out", type=Path)
        q.add_argument("--seed", type=int, default=42)
        if name in ("warehouse", "demo"):
            q.add_argument("--benchmark", action="store_true")
    q = subs.add_parser("case")
    q.add_argument("id")
    q = subs.add_parser("evaluate")
    q.add_argument("id")
    q.add_argument("--assignment", type=Path, required=True)
    q.add_argument("--evidence", type=Path, required=True)
    q = subs.add_parser("roi")
    for field, v in {
        "reviews": 1200,
        "minutes": 6,
        "wage": 45,
        "realization": 0.5,
        "support": 18000,
        "setup": 36000,
    }.items():
        q.add_argument("--" + field, type=float, default=v)
    for name in ("review", "verify", "serve"):
        q = subs.add_parser(name)
        q.add_argument("out", type=Path)
        q.add_argument("--revision", required=name == "serve")
        if name == "review":
            q.add_argument("--trust", type=Path, required=True)
            q.add_argument("--receipt", type=Path, required=True)
        if name == "serve":
            q.add_argument("--token-file", type=Path, required=True)
    a = p.parse_args()
    if a.action in MODES:
        return run(a.out, a.action, a.seed, getattr(a, "benchmark", False))
    if a.action == "roi":
        return investment(**{k: v for k, v in vars(a).items() if k != "action"})
    if a.action == "evaluate":
        return verify_evidence(
            lookup(a.id), read(a.evidence), assignment=read(a.assignment)
        )
    if a.action == "case":
        prof = lookup(a.id)
        return {
            "profile": prof,
            "nominal": proposal(prof),
            "disconnect": proposal(prof, True),
        }
    checked = verify(a.out, a.revision)
    if a.action == "review":
        return verify_review(
            read(a.trust), read(a.receipt), checked["revision"], int(time.time())
        )
    if a.action == "serve":
        from .review_api import serve

        return serve(a.out, checked["revision"], a.token_file)
    return checked


if __name__ == "__main__":
    try:
        result = main()
        print(json.dumps(result, indent=2, allow_nan=False))
        if result and result.get("status") == "HOLD":
            sys.exit(2)
    except (
        ValueError,
        PermissionError,
        KeyError,
        TypeError,
        OSError,
        RuntimeError,
        IndexError,
        OverflowError,
    ) as exc:
        print(
            json.dumps(
                {
                    "status": "HOLD",
                    "error": type(exc).__name__,
                    "physical_authorized": False,
                }
            ),
            file=sys.stderr,
        )
        sys.exit(2)
