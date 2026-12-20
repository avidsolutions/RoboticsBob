"""Offline entry point. Every demonstration is a new run with a digest-bound report."""

from __future__ import annotations

import csv
import json
import time
from importlib import import_module
from pathlib import Path

from partner import parse
from rb.common import canonical, files, put, read, require, sha

from . import ledger, registry
from .core import PROFILES, VERSION, economics, investment
from .reconcile import reconcile

BASE = Path(__file__).resolve().parents[1]
DEST = {
    "maintenance": ["EAM", "ORCHESTRATE"],
    "warehouse": ["WMS", "INVENTORY"],
    "assembly": ["MES"],
    "catalog": ["ORCHESTRATE"],
    "finance": ["ERP"],
}
MODES = ("demo", *PROFILES, "catalog", "benchmark")


def source_digest():
    paths = [
        p
        for d in ("enterprise", "rb")
        for p in (BASE / d).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    ]
    paths.extend(
        BASE / n
        for n in (
            "engine.py",
            "partner.py",
            "requirements.txt",
            "requirements-macos-arm64.lock",
        )
    )
    return sha(
        canonical({p.relative_to(BASE).as_posix(): sha(p.read_bytes()) for p in paths})
    )


def matrix(path, rows):
    def cell(value):
        text = (
            json.dumps(value, ensure_ascii=False)
            if isinstance(value, (dict, list))
            else str(value)
        )
        if type(value) == str and text.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + text
        return "" if value is None else text

    with path.open("x", newline="", encoding="utf-8") as stream:
        w = csv.writer(stream)
        w.writerow(rows[0].keys())
        for row in rows:
            w.writerow([cell(row[k]) for k in rows[0]])


def load_events(p):
    require(p.stat().st_size <= 32 * 1024**2, "trace too large")
    return parse(p.read_bytes())


def streams(out, selected, catalog, accounting):
    data = {name: load_events(out / name / "events.json") for name in selected}
    if catalog:
        data["catalog"] = catalog
    if accounting:
        data["finance"] = [
            {
                "actor": "controller",
                "kind": "cost_preview",
                "subject": row["source"],
                "data": row,
            }
            for row in accounting["entries"]
        ]
    # Different offline runs must not collide at a shared replay receiver.
    # An identical tape keeps its source across archive extraction and restart.
    batch = sha(canonical(data))[:20]
    return {f"{k}-{batch}": (v, DEST[k]) for k, v in data.items()}


def metrics(out, selected):
    result = {}
    for name in selected:
        s = read(out / name / "summary.json")
        result[name] = economics(s["metrics"])
        if name == "warehouse":
            result["fixed"] = economics(s["baseline_metrics"])
    return result


def alerts(out, kpis, paired):
    issues = []
    if "maintenance" in kpis:
        model = read(out / "maintenance/detector-comparison.json")
        if not model["methods"]["conditioned"]["frozen_budget_met"]:
            issues.append(
                {
                    "area": "maintenance",
                    "reason": "Higher-load false alarms exceeded the calibration budget",
                    "action": "Keep the revised candidate offline pending independent site evidence.",
                }
            )
    if "warehouse" in kpis:
        if kpis["warehouse"]["verified"] < kpis["warehouse"]["attempted"]:
            issues.append(
                {
                    "area": "warehouse",
                    "reason": "Orders remain unverified",
                    "action": "Reconcile damage holds and outstanding receipts before credit.",
                }
            )
        if not read(out / "warehouse/summary.json")["guardrails"]["accepted"]:
            issues.append(
                {
                    "area": "warehouse",
                    "reason": "Shift guardrail failed",
                    "action": "Retain fixed dispatch for comparison.",
                }
            )
    if (
        "assembly" in kpis
        and not read(out / "assembly/summary.json")["quality"]["autonomous_kit"]
    ):
        issues.append(
            {
                "area": "assembly",
                "reason": "Assisted retry required",
                "action": "Keep the recovery operator in the procedure.",
            }
        )
    if paired:
        summary = read(out / "benchmark/summary.json")
        if not summary["guardrails_accepted"]:
            issues.append(
                {
                    "area": "benchmark",
                    "reason": "Guardrail rejection",
                    "action": "Inspect rejected seeds.",
                }
            )
        if summary["mean_per_shift"]["mean_recovery_s"]["delta"] > 0:
            issues.append(
                {
                    "area": "benchmark",
                    "reason": "Mean recovery time increased",
                    "action": "Review incident latency before changing dispatch.",
                }
            )
    return issues


def scope(mode):
    require(mode in MODES, "unknown mode")
    return PROFILES if mode == "demo" else (mode,) if mode in PROFILES else ()


def run(out, mode="demo", seed=42, benchmark=False):
    selected = scope(mode)
    require(type(seed) == int and 0 <= seed < 2**30, "seed out of range")
    paired = mode == "benchmark" or benchmark
    require(
        not benchmark or mode in ("warehouse", "demo"), "invalid benchmark selection"
    )
    root = Path(out)
    require(
        not root.is_symlink() and not root.resolve().is_relative_to(BASE),
        "use a fresh directory outside source",
    )
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    # Keep a partial run for diagnosis. Only a fully checked manifest represents a complete run.
    out = root.resolve()
    start = source_digest()
    durations = {}
    for key in selected:
        then = time.monotonic()
        (out / key).mkdir()
        import_module("enterprise." + key).run(out / key, seed)
        durations[key] = round(time.monotonic() - then, 5)
    if paired:
        from .warehouse import benchmark as compare

        then = time.monotonic()
        compare(out / "benchmark", range(seed + 1000, seed + 1020))
        durations["paired"] = round(time.monotonic() - then, 5)
    kpis = metrics(out, selected)
    catalog = []
    if mode in ("catalog", "demo"):
        checks, catalog = registry.scenarios()
        matrix(out / "coverage.csv", list(registry.profiles().values()))
        put(out / "contracts.json", checks)
    accounting = None
    if kpis:
        put(out / "kpis.json", kpis)
        matrix(out / "kpis.csv", [{"workflow": k, **v} for k, v in kpis.items()])
        (out / "metrics.prom").write_text(
            "".join(
                f'roboticsbob_{k}{{workflow="{w}",environment="simulation"}} {v}\n'
                for w, row in kpis.items()
                for k, v in row.items()
                if type(v) in (float, int)
            )
        )
        accounting = put(out / "erp-preview.json", reconcile(out, kpis))
    observations = streams(out, selected, catalog, accounting)
    journal = ledger.publish(out, observations) if observations else None
    report = put(
        out / "report.json",
        {
            "version": VERSION,
            "source": start,
            "mode": mode,
            "seed": seed,
            "paired": paired,
            "workflows": list(selected),
            "contracts": len(catalog) * 9,
            "elapsed_wall_s": durations,
            "kpis": kpis,
            "journal": journal,
            "issues": alerts(out, kpis, paired),
            "investment": investment(),
            "environment": "offline-simulation",
            "physical_authorized": False,
            "production_release": "HOLD",
        },
    )
    if mode == "demo":
        from .dashboard import render

        render(out, report)
    require(start == source_digest(), "code changed during execution")
    put(out / "manifest.json", files(out))
    return verify(out)


def verify(out, revision=None):
    out = Path(out)
    require(out.is_dir() and not out.is_symlink(), "invalid run directory")
    inventory = files(out)
    key = inventory.pop("manifest.json")
    require(
        (revision is None or key == revision)
        and inventory == read(out / "manifest.json"),
        "evidence or pinned revision mismatch",
    )
    report = read(out / "report.json")
    require(
        type(report["seed"]) is int and 0 <= report["seed"] < 2**30, "invalid run seed"
    )
    mode = report["mode"]
    selected = scope(mode)
    require(
        report["version"] == VERSION
        and report["source"] == source_digest()
        and report["environment"] == "offline-simulation"
        and report["physical_authorized"] is False
        and report["production_release"] == "HOLD",
        "revision or scope mismatch",
    )
    require(
        report["workflows"] == list(selected)
        and type(report["paired"]) is bool
        and (mode != "benchmark" or report["paired"]),
        "wrong profile",
    )
    kpis = metrics(out, selected)
    require(
        kpis == report["kpis"]
        and report["issues"] == alerts(out, kpis, report["paired"]),
        "report counters or exceptions mismatch",
    )
    accounting = None
    catalog = []
    if selected:
        for name in selected:
            require(
                read(out / name / "summary.json")["seed"] == report["seed"],
                "scenario seed mismatch",
            )
        accounting = reconcile(out, kpis)
        require(
            accounting == read(out / "erp-preview.json")
            and kpis == read(out / "kpis.json"),
            "business readback mismatch",
        )
    if report["paired"]:
        s = read(out / "benchmark/summary.json")
        pairs = load_events(out / "benchmark/shifts.json")
        require(
            [x["seed"] for x in pairs] == s["seed_list"]
            and [x["seed"] for x in pairs if not x["guardrails"]["accepted"]]
            == s["rejected_seeds"]
            and s["guardrails_accepted"] is (not s["rejected_seeds"]),
            "invalid paired records",
        )
        from statistics import mean

        from .warehouse import MEASURES

        require(set(s["mean_per_shift"]) == set(MEASURES), "missing measures")
        for measure in MEASURES:
            row = s["mean_per_shift"][measure]
            values = [p["adaptive_minus_baseline"][measure] for p in pairs]
            if None in values:
                require(row is None, "undefined benchmark measure")
                continue
            require(
                row["baseline"]
                == round(mean(p["baseline_metrics"][measure] for p in pairs), 6)
                and row["adaptive"]
                == round(mean(p["metrics"][measure] for p in pairs), 6)
                and row["delta"] == round(mean(values), 6)
                and row["lower"] == sum(v < 0 for v in values)
                and row["higher"] == sum(v > 0 for v in values),
                "paired benchmark mismatch",
            )
        require(
            s["pairs"] == 20
            and s["seed_list"]
            == list(range(report["seed"] + 1000, report["seed"] + 1020)),
            "incomplete paired run",
        )
    if mode in ("catalog", "demo"):
        checks, catalog = registry.scenarios()
        require(
            read(out / "contracts.json") == checks
            and report["contracts"] == len(checks),
            "scenario replay mismatch",
        )
    data = streams(out, selected, catalog, accounting)
    if data:
        tip = ledger.GENESIS
        n = 0
        acks = 0
        with (out / "events.ndjson").open("rb") as f:
            for name, (rows, sinks) in data.items():
                for i, row in enumerate(rows):
                    raw = canonical(ledger.event(name, i, row))
                    require(f.readline(65538) == raw + b"\n", "event trace mismatch")
                    tip = sha(tip.encode() + raw + canonical(sorted(sinks)))
                    n += 1
                    acks += len(sinks)
            require(not f.read(1), "extra event")
        j = report["journal"]
        require(
            (j["tip"], j["event_count"], j["confirmed"], j["pending"])
            == (tip, n, acks, 0),
            "receipt or chain mismatch",
        )
    return {
        "status": "CONSISTENT",
        "version": VERSION,
        "mode": mode,
        "revision": key,
        "files": len(inventory),
        "issues": report["issues"],
        "physical_authorized": False,
        "production_release": "HOLD",
    }
