"""Local Python API, terminal runner and evidence replay for a single Bob package."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import engine

ROOT = Path(__file__).resolve().parent
META = json.loads((ROOT / "partner.json").read_text(encoding="utf-8"))
ROUTES = {
    row["id"]: row
    for row in json.loads((ROOT / "routes.json").read_text(encoding="utf-8"))
}
LIMIT = 512 * 1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(data):
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def pairs(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise ValueError("Repeated JSON key.")
        obj[key] = value
    return obj


def valid(value, depth=0):
    if depth > 32:
        raise ValueError("Too many nested objects.")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Use finite values.")
    if isinstance(value, str):
        value.encode("utf-8")
    if type(value) is dict:
        for k, v in value.items():
            if type(k) is not str:
                raise ValueError("Use string keys.")
            valid(k, depth + 1)
            valid(v, depth + 1)
    elif type(value) is list:
        for item in value:
            valid(item, depth + 1)
    elif value is not None and type(value) not in (str, int, float, bool):
        raise ValueError("Use JSON data.")


def parse(raw):
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)
    valid(value)
    return value


def load(path, limit=LIMIT):
    target = (ROOT / path).resolve(strict=True)
    if (
        not target.is_relative_to(ROOT)
        or target.suffix != ".json"
        or not target.is_file()
    ):
        raise ValueError("Use a JSON file within the project.")
    with target.open("rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("File exceeds the limit.")
    return parse(raw)


def evaluate(route, data):
    """No persistence. Input is one JSON object, never a command or file name."""
    if not isinstance(route, str) or route not in ROUTES or type(data) is not dict:
        raise ValueError("Choose one route and its JSON object.")
    valid(data)
    raw = canonical(data)
    if len(raw) > LIMIT:
        raise ValueError("Reduce the input to 512 KiB.")
    try:
        result = engine.run(route, data)
    except (KeyError, TypeError, IndexError, OverflowError, ArithmeticError) as exc:
        raise ValueError(
            "Check types, ranges and required fields against the example."
        ) from exc
    if (
        result.get("status") not in ("HOLD", "REVIEW")
        or not result.get("summary")
        or not result.get("next")
    ):
        raise RuntimeError("Incomplete tool response")
    packet = dict(
        partner=META["id"],
        version=META["version"],
        route=route,
        input_sha256=digest(raw),
        engine_sha256=digest((ROOT / "engine.py").read_bytes()),
        scope="local decision support",
        result=result,
    )
    if len(canonical(packet)) > 2_000_000:
        raise ValueError("Reduce output size.")
    return json.loads(canonical(packet))


def archive(packet):
    folder = ROOT / "reports"
    if folder.is_symlink():
        raise ValueError("Choose a workspace with a local reports directory.")
    folder.mkdir(exist_ok=True)
    path = folder / (digest(canonical(packet)) + ".json")
    raw = json.dumps(packet, indent=2).encode() + b"\n"
    if len(raw) > 4_000_000:
        raise ValueError("Reduce output size.")
    try:
        with path.open("xb") as f:
            f.write(raw)
    except FileExistsError:
        if path.is_symlink() or not path.is_file() or path.read_bytes() != raw:
            raise ValueError(
                "Report conflict. Preserve prior evidence and inspect the workspace."
            )
    return path.relative_to(ROOT).as_posix()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "route", choices=["list", "doctor", *ROUTES], nargs="?", default="list"
    )
    p.add_argument("file", nargs="?")
    opts = p.add_mutually_exclusive_group()
    opts.add_argument(
        "--save", action="store_true", help="Save a new content-addressed report"
    )
    opts.add_argument(
        "--verify",
        metavar="REPORT",
        help="Compare an earlier JSON report with this replay",
    )
    a = p.parse_args()
    if a.route in ("list", "doctor"):
        if a.file or a.save or a.verify:
            p.error("This operation takes no input.")
        if a.route == "list":
            for key, row in ROUTES.items():
                print(key, "—", row["goal"])
        else:
            for key in ROUTES:
                for suffix, status in (("", "REVIEW"), ("-hold", "HOLD")):
                    actual = evaluate(key, load(f"examples/{key}{suffix}.json"))[
                        "result"
                    ]["status"]
                    if actual != status:
                        raise ValueError(
                            f"Failed example for {key}. Re-extract a clean copy."
                        )
                print(key, "— both examples passed")
        return 0
    if not a.file:
        p.error("Specify a local input file. See examples/" + a.route + ".json")
    packet = evaluate(a.route, load(a.file))
    if a.verify and canonical(load(a.verify, 4_000_000)) != canonical(packet):
        print(
            "STALE — report, input, tool or result changed. Review a new run.",
            file=sys.stderr,
        )
        return 3
    if a.save:
        print(archive(packet), file=sys.stderr)
    print(json.dumps(packet, indent=2))
    return 0 if packet["result"]["status"] == "REVIEW" else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, RecursionError) as error:
        msg = (
            str(error)
            if type(error) is ValueError
            else "Check UTF-8 JSON, file location and the selected workflow."
        )
        print("INPUT ERROR —", msg, file=sys.stderr)
        sys.exit(1)
