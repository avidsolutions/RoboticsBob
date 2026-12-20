"""Read-only independent projections from local system records, including failures."""

import csv
from collections import Counter

from rb.common import canonical, read, require, sha


def asset(out):
    from .maintenance import Detector, audit_closed

    model = Detector()
    records = read(out / "records.json")
    approvals = read(out / "events.json")
    orders = set()
    for key, row in records.items():
        audit_closed(row, model)
        closure = row["closure_evidence"]
        digest = sha(canonical(closure))
        order = closure["order"]
        require(
            key == closure["incident"] and order not in orders, "ambiguous EAM receipt"
        )
        orders.add(order)
        trace = [
            e
            for e in approvals
            if e["data"]["incident"] == key
            and e["kind"] in ("closure_approved", "closure_confirmed")
        ]
        require(
            [e["kind"] for e in trace] == ["closure_approved", "closure_confirmed"]
            and trace[0]["data"]["evidence"] == digest
            and trace[0]["actor"] != closure["verifier"],
            "missing independent approval",
        )
    return {"system": "EAM", "confirmed": len(orders), "orders": sorted(orders)}


def wms(out):
    with (out / "orders.csv").open(newline="", encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    require(len(rows) == 1000 == len({r["order"] for r in rows}), "ambiguous WMS order")
    stock = Counter()
    received = Counter()
    holds = Counter()
    shipped = late = 0
    for r in rows:
        require(
            r["sku"]
            and r["rack"]
            and (r["status"] == "confirmed") == bool(r["verified_s"]),
            "invalid inventory receipt",
        )
        if r["picked_s"]:
            stock[r["sku"]] += 1
        if r["delivered_s"]:
            require(
                r["picked_s"]
                and int(r["released_s"]) <= int(r["picked_s"]) <= int(r["delivered_s"]),
                "delivery before pick",
            )
            shipped += 1
        if r["verified_s"]:
            require(
                r["delivered_s"]
                and int(r["delivered_s"]) <= int(r["verified_s"])
                and int(r["receipt_attempts"]) > 0,
                "missing delivery",
            )
            received[r["sku"]] += 1
            late += int(r["verified_s"]) > int(r["due_s"])
        else:
            holds[r["status"]] += 1
    require(received <= stock, "receipt exceeds issues")
    return {
        "system": "WMS",
        "confirmed": received.total(),
        "delivered": shipped,
        "late": late,
        "exceptions": dict(holds),
        "inventory": {
            "picked_by_sku": dict(stock),
            "confirmed_by_sku": dict(received),
            "in_transit_or_held_by_sku": dict(stock - received),
        },
    }


def mes(out):
    sequence = read(out / "sequence.json")
    require(len(sequence) == 2, "incomplete kit")
    prev = None
    for row, step, name in zip(
        sequence,
        ("sort-shield", "seat-connector"),
        ("recovered-grasp", "connector"),
        strict=True,
    ):
        result = read(out / name / "result.json")
        require(
            result["success"]
            and row
            == {
                "lot": "kit-001",
                "step": step,
                "report_sha256": sha(canonical(result)),
                "previous_sha256": prev,
            },
            "missing or changed assembly evidence",
        )
        if step == "seat-connector":
            require(
                result["release_settled"] and not result["rim_contact"],
                "connector hold",
            )
        prev = sha(canonical(row))
    return {
        "system": "MES",
        "lot": "kit-001",
        "confirmed": len(sequence),
        "final_receipt": prev,
    }


def reconcile(root, measurements):
    """ERP preview in integer cents. Cost is incurred even when a task is held."""
    entries = []
    for key, adapter in (("maintenance", asset), ("warehouse", wms), ("assembly", mes)):
        if key not in measurements:
            continue
        row = adapter(root / key)
        k = measurements[key]
        require(row["confirmed"] == k["verified"], "downstream count mismatch")
        if key == "warehouse":
            m = read(root / key / "summary.json")["metrics"]
            require(
                row["delivered"] == k["completed"]
                and row["late"] == m["late_orders"]
                and row["confirmed"] + sum(row["exceptions"].values())
                == k["attempted"],
                "WMS reconciliation failed",
            )
        entries.append(
            {
                "source": key,
                "evidence": row,
                "cost_cents": round(100 * k["cost_usd"]),
                "modeled_value_cents": round(100 * k["value_usd"]),
            }
        )
    return {
        "scope": "ERP preview in USD, simulation only",
        "entries": entries,
        "posted": False,
    }
