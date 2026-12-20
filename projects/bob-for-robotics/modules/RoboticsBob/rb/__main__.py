"""RoboticsBob local engineering CLI. No external command or control surface."""

import argparse, json, sys
from pathlib import Path
from . import workflow as w, requirements as req
from .common import read, require


def main():
    p = argparse.ArgumentParser(prog="python -m rb", description=__doc__)
    c = p.add_subparsers(dest="command", required=True)
    c.add_parser("plan").add_argument("goal")
    for name in (
        "build",
        "demo",
        "iterate",
        "resume",
        "run-sim",
        "status",
        "verify",
        "rl",
    ):
        a = c.add_parser(name)
        a.add_argument("project", type=Path)
        if name in ("build", "iterate"):
            a.add_argument("goal")
            a.add_argument("--teaching", type=Path)
            if name == "iterate":
                a.add_argument("--previous", type=Path, required=True)
        if name in ("resume", "build", "iterate"):
            a.add_argument("--until", choices=w.ORDER[:8], default="bundle")
        if name == "run-sim":
            a.add_argument("--revision", required=True)
    args = p.parse_args()
    op = args.command
    if op == "plan":
        return w.overview(args.goal)
    root = args.project
    if op == "rl":
        from .rl import experiment

        require(not root.resolve().is_relative_to(w.ROOT), "use an external directory")
        root.mkdir(mode=0o700, parents=True)
        return experiment(root)
    if op in ("build", "iterate", "demo"):
        parent = None
        if op == "iterate":
            previous = w.verify(args.previous)
            require(previous["done"] == w.ORDER, "a measured baseline is required")
            parent = dict(
                revision=previous["head"],
                score=read(args.previous / "qualification/acceptance.json")["score"],
            )
        w.start(
            root,
            req.DEFAULT if op == "demo" else args.goal,
            read(args.teaching) if getattr(args, "teaching", None) else None,
            parent,
        )
    if op == "demo":
        state = w.advance(root)
        return w.summary(w.advance(root, "analysis", state["head"]))
    if op == "run-sim":
        return w.summary(w.advance(root, "analysis", args.revision))
    if op in ("status", "verify"):
        state = w.verify(root, strict=op == "verify")
        return w.summary(state)
    return w.summary(w.advance(root, args.until))


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2, allow_nan=False))
    except (
        ValueError,
        OSError,
        RuntimeError,
        ModuleNotFoundError,
        TypeError,
        KeyError,
        LookupError,
        OverflowError,
    ) as exc:
        print(
            json.dumps(
                {
                    "status": "HOLD",
                    "error": type(exc).__name__,
                    "message": str(exc)[:230],
                }
            ),
            file=sys.stderr,
        )
        sys.exit(2)
