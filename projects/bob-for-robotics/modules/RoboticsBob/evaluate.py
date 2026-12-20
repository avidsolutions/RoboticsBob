"""Semantic regressions for the installed project. No inputs or results are logged.

Each route has its REVIEW fixture, HOLD fixture and one explicit change to
the REVIEW fixture. Compare object subsets recursively, require exact array
length and order, and reject type changes including booleans for integers.
"""

import json
import re
import sys

CASES = ("review", "hold", "challenge")


def require(condition):
    if not condition:
        raise ValueError("Invalid evaluation setup")


def matches(observed, expected):
    if type(observed) is not type(expected):
        return False
    if isinstance(expected, dict):
        return bool(expected) and all(
            k in observed and matches(observed[k], v) for k, v in expected.items()
        )
    if isinstance(expected, list):
        return len(observed) == len(expected) and all(
            matches(a, b) for a, b in zip(observed, expected)
        )
    return observed == expected


def change(data, path, value):
    require(type(path) is list and path)
    current = data
    for key in path:
        require(
            (type(current) is list and type(key) is int and 0 <= key < len(current))
            or (type(current) is dict and type(key) is str and key in current)
        )
        parent, current = current, current[key]
    require(current != value)
    parent[key] = value


def coverage(api):
    rows = api.load("routes.json")
    ids = [row["id"] for row in rows]
    require(
        ids
        and all(
            type(key) is str and re.fullmatch("[a-z][a-z0-9-]{0,63}", key)
            for key in ids
        )
    )
    corpus = api.load("evals/expectations.json")
    require(
        type(corpus) is dict
        and len(ids) == len(corpus)
        and set(ids) == set(corpus) == set(api.ROUTES)
    )
    for key in ids:
        group = corpus[key]
        require(type(group) is dict and set(group) == set(CASES))
        for name, spec in group.items():
            allowed = {"status", "fields", "absent"}
            if name == "challenge":
                allowed.update(("replace", "with", "why"))
                require(type(spec["why"]) is str and spec["why"].strip())
            else:
                require(spec["status"] == name.upper())
            require(set(spec) <= allowed and spec["status"] in ("REVIEW", "HOLD"))
            fields = spec["fields"]
            require(type(fields) is dict and fields and "status" not in fields)
            absent = spec.get("absent", [])
            require(type(absent) is list and all(type(k) is str and k for k in absent))
    return corpus


def check(api, key, name, spec):
    suffix = "-hold" if name == "hold" else ""
    data = api.load(f"examples/{key}{suffix}.json")
    if name == "challenge":
        change(data, spec["replace"], spec["with"])
    packet = api.evaluate(key, data)
    if packet["partner"] != api.META["id"] or packet["route"] != key:
        return "identity mismatch"
    result = packet["result"]
    if result["status"] != spec["status"]:
        return "decision mismatch"
    if any(k in result for k in spec.get("absent", [])):
        return "unexpected disclosure"
    if not matches(result, spec["fields"]):
        return "evidence mismatch"
    return "ok"


def report(cases):
    passed = sum(row["passed"] for row in cases)
    return {"passed": passed, "failed": len(cases) - passed, "cases": cases}


def run(api):
    try:
        corpus = coverage(api)
    except Exception:
        # Never reflect raw exception content, paths or input values.
        return report(
            [
                {
                    "route": None,
                    "case": "coverage",
                    "passed": False,
                    "reason": "invalid corpus or route coverage",
                }
            ]
        )
    results = []
    for key, group in corpus.items():
        for name in CASES:
            try:
                reason = check(api, key, name, group[name])
            except Exception:
                reason = "fixture, mutation or evaluation error"
            results.append(
                {"route": key, "case": name, "passed": reason == "ok", "reason": reason}
            )
    return report(results)


if __name__ == "__main__":
    try:
        import partner
    except Exception:
        partner = None
    output = run(partner)
    print(json.dumps(output, sort_keys=True))
    sys.exit(1 if output["failed"] else 0)
