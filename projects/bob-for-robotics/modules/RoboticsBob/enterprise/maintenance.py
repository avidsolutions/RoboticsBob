"""Offline industrial inspection, technician workflow and independent repair checks."""

from __future__ import annotations

import random
import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

from rb.common import canonical, put, require, sha

from .calibration import evaluate as evaluate_challenger
from .core import authorize, economics
from .maintenance_sensors import (
    FEEDS,
    MIN_FALL,
    RECOVERY_SCORE,
    SITE,
    THRESHOLD,
    Detector,
    compare_detectors,
    normalize,
    simulate,
)
from .maximo import PREFIX, Hold, LocalManage, Maximo

# Synthetic roster. The fixture's role names are not deployable credentials.
ROSTER = {
    "patrol_A": "inspector",
    "survey_B": "inspector",
    "plan_1": "planner",
    "approve_1": "approver",
    "tech_1": "technician",
    "verify_1": "verifier",
    "close_1": "supervisor",
}
CHARGES = {
    "review_usd_h": 48,
    "labor_usd_h": 84,
    "ticket_usd": 4,
    "probe_usd": 1.5,
    "inspection_s": 15,
    "probe_kw": 0.18,
    "verified_resolution_value_usd": 110,
}
CATEGORIES = ("normal", "duplicate", "lost_reply", "wrong_asset", "failed_repair")
CASES = tuple(
    (category, n, 3000 + group * 100 + n)
    for group, category in enumerate(CATEGORIES)
    for n in range(20)
)


def permit(actor, action):
    authorize(ROSTER.get(actor), action)


class Incident:
    """One simulated incident. Active orders and the handled evidence survive retries."""

    def __init__(
        self,
        service: LocalManage,
        model: Detector,
        incident_id: str,
        asset: str,
        start=100,
    ):
        self.service = service
        self.model = model
        self.asset = asset
        self.name = incident_id
        self.start = self.now = start
        self.events = []
        self.observations = []
        self.before = []
        self.api = Maximo(SITE, service, self.wait, self.system)
        self.state = "INSPECT"
        self.order = None
        self.repair_time = None
        self.last_check = None
        self.repair_actor = None
        self.approver = None
        self.checker = None
        self.report = None
        self.proofs = []
        self.review_s = 0
        self.repair_s = 0
        self.alerts = 0
        self.probe_count = 0
        self.service.db.execute(
            "CREATE TABLE IF NOT EXISTS handled (digest TEXT PRIMARY KEY, incident TEXT)"
        )

    def wait(self, seconds):
        require(
            type(seconds) is int and seconds > 0, "positive clock increment required"
        )
        self.now += seconds

    def log(self, actor, kind, **data):
        self.events.append(
            {
                "actor": actor,
                "kind": kind,
                "subject": self.asset,
                "data": {
                    "incident": self.name,
                    "at_s": self.now,
                    "phase": self.state,
                    "order": self.order["wonum"] if self.order else None,
                    "status": self.order["status"] if self.order else None,
                    **data,
                },
            }
        )

    def system(self, kind, asset, data):
        require(asset == self.asset, "mixed asset message")
        self.log("gateway", kind, **data)

    def _capture(self, raw):
        row = normalize(raw, self.asset, self.now)
        permit(row.robot, "inspect")
        result = self.model.score(row)
        with self.service.db:
            self.service.db.execute(
                "INSERT INTO handled VALUES(?,?)", (row.digest, self.name)
            )
        self.observations.append(
            {
                "raw": raw.copy(),
                "at_s": self.now,
                "normalized": asdict(row),
                "decision": result,
            }
        )
        self.log(
            row.robot,
            "reading",
            capture_sha256=row.digest,
            observed_s=row.tick,
            **result,
        )
        return row, result["score"]

    def inspect(self, raw):
        require(self.state in ("INSPECT", "REQUEST"), "inspection phase required")
        try:
            row, score = self._capture(raw)
        except sqlite3.IntegrityError:
            self.log("gateway", "capture_replay")
            return
        if score < THRESHOLD:
            if not self.before:
                self.state = "NORMAL"
                self.log(raw["source"], "normal")
                return
            self.state = "HOLD"
            raise Hold("contradictory inspection")
        self.alerts += 1
        self.before.append((row, score))
        self.state = "REQUEST"
        self.log(
            row.robot,
            "abnormal",
            risk="bearing anomaly hypothesis",
            capture_sha256=row.digest,
        )
        if len(self.before) > 1:
            self.log("plan_1", "alerts_correlated", count=len(self.before))

    def request(self, actor):
        permit(actor, "request")
        require(
            self.state == "REQUEST"
            and self.before
            and self.now - self.before[0][0].tick <= 90,
            "missing or stale inspection",
        )
        record = self.api.asset(self.asset)
        histories = self.api.orders(self.asset)
        recent = sum(
            o["status"] == "CLOSE"
            and o["description"].startswith(PREFIX + " VERIFIED ")
            for o in histories
        )
        self.order = self.api.eligible(histories)
        self.state = "PENDING"
        self.pre_evidence = {
            "incident": self.name,
            "readings": [r.digest for r, _ in self.before],
            "asset": record,
            "history": histories,
            "model": self.model.provenance,
        }
        self.pre_digest = sha(canonical(self.pre_evidence))
        self.log(
            actor,
            "approval_requested",
            asset_status=record["status"],
            prior_verified_orders=recent,
            priority="recurring" if recent else "first observation",
            disposition="update" if self.order else "create",
            evidence=self.pre_digest,
        )
        return self.pre_digest

    def approve(self, actor, digest):
        permit(actor, "approve")
        require(
            self.state == "PENDING"
            and self.pre_digest == digest
            and self.now - self.before[0][0].tick <= 90,
            "approval mismatch or expiry",
        )
        self.approver = actor
        self.review_s += 30
        self.state = "RECONCILING"
        self.log(actor, "approved", evidence=digest)
        prior = self.order
        self.order = self.api.record(self.asset, "DETECTED", digest, prior)
        if self.order["status"] == "WAPPR":
            self._transition("APPR")
        require(self.order["status"] in {"APPR", "INPRG"}, "order needs site approval")
        self.state = "AUTHORIZED"
        self.log(
            actor,
            "existing_updated" if prior else "order_created",
            status=self.order["status"],
            evidence=digest,
        )

    def _transition(self, status):
        # This is a different route from the REST client and only available in the simulator.
        old = self.order
        self.service.transition(old, status)
        orders = [r for r in self.api.orders(self.asset) if r["wonum"] == old["wonum"]]
        if (
            len(orders) != 1
            or orders[0]["status"] != status
            or orders[0]["description"] != old["description"]
        ):
            raise Hold("site decision not confirmed")
        self.order = orders[0]

    def repair(self, actor):
        permit(actor, "repair")
        require(
            self.state in ("AUTHORIZED", "REWORK") and actor != self.approver,
            "technician assignment denied",
        )
        if self.order["status"] == "APPR":
            self._transition("INPRG")
        self.log(
            actor,
            "technician_review",
            reviewed_record_sha256=sha(canonical(self.order)),
        )
        self.wait(30)
        self.wait(600)
        self.repair_s += 600
        self.review_s += 30
        self.repair_actor = actor
        self.repair_time = self.now
        self.state = "REPAIRED"
        self.proofs = []
        self.last_check = None
        self.report = None
        self.log(
            actor,
            "repair_reported",
            business_complete=False,
            status=self.order["status"],
        )

    def verify(self, actor, raw):
        permit(actor, "verify")
        require(
            self.state == "REPAIRED"
            and actor not in (self.repair_actor, self.approver),
            "verification not allowed",
        )
        row = normalize(raw, self.asset, self.now)
        require(
            row.robot != self.before[0][0].robot and row.tick > self.repair_time,
            "need independent post-repair evidence",
        )
        require(
            self.last_check is None or row.tick - self.last_check >= 10,
            "readings too close or out of order",
        )
        require(
            not self.proofs or row.tick - self.proofs[0]["at_s"] <= 90,
            "verification window expired",
        )
        require(
            abs(row.load - self.before[0][0].load) <= 0.05, "operating point changed"
        )
        row, score = self._capture(raw)
        self.last_check = row.tick
        drop = 1 - score / min(s for r, s in self.before)
        passed = score <= RECOVERY_SCORE and drop >= MIN_FALL
        self.proofs.append(
            {
                "sha256": row.digest,
                "at_s": row.tick,
                "score": score,
                "drop": round(drop, 5),
                "accepted": passed,
            }
        )
        self.log(actor, "verification_sample", **self.proofs[-1])
        if passed and len(self.proofs) < 2:
            return
        self.checker = actor
        status = "VERIFIED" if passed else "REWORK"
        packet = {
            "incident": self.name,
            "asset": self.asset,
            "order": self.order["wonum"],
            "before": self.pre_digest,
            "repair_s": self.repair_time,
            "observations": self.proofs.copy(),
            "model": self.model.provenance["model"],
            "verifier": actor,
            "result": status,
        }
        digest = sha(canonical(packet))
        # Never leave a failed or interrupted comparison in a closable state.
        self.state = "RECONCILING"
        self.order = self.api.record(self.asset, status, digest, self.order)
        self.report = packet
        self.state = status
        self.log(
            actor,
            "verification_passed" if passed else "reinspection_failed",
            evidence=digest,
            report=packet,
        )

    def close(self, actor, digest):
        permit(actor, "close")
        require(
            self.state == "VERIFIED"
            and actor not in (self.repair_actor, self.approver, self.checker),
            "closure blocked",
        )
        require(
            self.now - self.last_check <= 90
            and self.report
            and sha(canonical(self.report)) == digest
            and self.order["description"] == f"{PREFIX} VERIFIED {digest}",
            "stale or mismatched closure evidence",
        )
        self.review_s += 30
        self.log(actor, "closure_approved", evidence=digest)
        self.state = "RECONCILING"
        self._transition("COMP")
        self._transition("CLOSE")
        self.state = "CLOSED"
        self.log(
            actor,
            "closure_confirmed",
            evidence=digest,
            status="CLOSE",
            business_complete=True,
        )

    def evidence(self, history):
        return {
            "approval_evidence": self.pre_evidence,
            "record": self.order,
            "history": history,
            "closure_evidence": self.report,
            "observations": self.observations,
        }

    def counts(self):
        return Counter(event["kind"] for event in self.events)


def scene(service, model, asset, name, category, seed, variant=0, start=100):
    """Replay a fault script with deterministic virtual time and explicit identities."""
    rng = random.Random(seed)
    c = Incident(service, model, name, asset, start)

    def reading(robot, level, at=None):
        c.probe_count += 1
        c.wait(CHARGES["inspection_s"])
        return simulate(
            rng, asset, robot, c.now if at is None else at, level, scripted=True
        )

    first = reading(FEEDS[0], 0 if category == "normal" else 1.0)
    c.inspect(first)
    if c.state == "NORMAL":
        return c
    if category in ("duplicate", "showcase"):
        c.inspect(reading(FEEDS[1], 0.98))
        c.inspect(first)
    if category == "showcase":
        alias = reading(FEEDS[1], 1.0)
        alias["alias"] = "conveyor"
        try:
            c.inspect(alias)
        except ValueError:
            c.log(
                "plan_1",
                "ambiguous_held",
                raw=alias,
                review="manual reconciliation",
                assigned_to="tech_1",
            )
            c.review_s += 30
        else:
            raise AssertionError("ambiguous match accepted")
    c.wait(4)
    digest = c.request("plan_1")
    c.wait(30)
    c.approve("approve_1", digest)
    c.repair("tech_1")
    if category in ("failed_repair", "showcase"):
        c.verify("verify_1", reading(FEEDS[1], 0.9))
        require(c.state == "REWORK", "unresolved repair not detected")
        if category == "failed_repair":
            return c
        c.repair("tech_1")
    if category in ("showcase", "wrong_asset"):
        bad = reading(
            FEEDS[1], 0, at=c.repair_time - 1 if category == "showcase" else None
        )
        if category == "wrong_asset":
            if variant % 2:
                bad["alias"] = "conveyor"
            elif variant % 4:
                bad["alias"] = "south-conveyor"
            else:
                bad["tag"] = "C102"
        try:
            c.verify("verify_1", bad)
        except ValueError:
            c.review_s += 30
            c.log(
                "verify_1",
                "stale_rejected" if category == "showcase" else "asset_rejected",
                raw=bad,
                decision="HOLD",
            )
        else:
            raise AssertionError("bad reading accepted")
        if category == "wrong_asset":
            return c
    for _ in range(2):
        c.verify("verify_1", reading(FEEDS[1], 0))
    c.wait(30)
    c.close("close_1", sha(canonical(c.report)))
    return c


def _rates(incidents, baseline):
    """Compare the same scripted jobs. The naive route tickets every alert and trusts repair claims."""
    created = duplicates = verified = false = 0
    review_s = unresolved = repairs = probes = 0
    for c in incidents:
        counts = c.counts()
        new = (
            (c.alerts + counts["ack_unknown"]) if baseline else counts["order_created"]
        )
        created += new
        duplicates += max(0, new + counts["existing_updated"] - 1)
        probes += c.alerts if baseline else c.probe_count
        if c.state == "NORMAL":
            if baseline:
                probes += 1
            continue
        if baseline:
            review_s += 90 * new
            repairs += 600
            # Count each incident once. No confirmation from a technician's statement alone.
            false += int(
                bool(counts["reinspection_failed"] or counts["asset_rejected"])
            )
        else:
            review_s += c.review_s
            repairs += c.repair_s
            verified += int(c.state == "CLOSED")
            false += int(
                c.state == "CLOSED"
                and (
                    not c.report
                    or c.report["result"] != "VERIFIED"
                    or len(c.proofs) != 2
                )
            )
        unresolved += int(c.state != "CLOSED") if not baseline else 1
    cost = (
        review_s * CHARGES["review_usd_h"] / 3600
        + repairs * CHARGES["labor_usd_h"] / 3600
        + created * CHARGES["ticket_usd"]
        + probes * CHARGES["probe_usd"]
    )
    return {
        "created": created,
        "duplicates": duplicates,
        "false_closures": false,
        "verified": verified,
        "unresolved": unresolved,
        "review_s": review_s,
        "costs_usd": round(cost, 2),
        "per_confirmed_usd": round(cost / verified, 2) if verified else None,
    }


def benchmark(model):
    records = []
    summary = {}
    for category in CATEGORIES:
        cases = []
        duplicates = false_closures = 0
        for cat, n, seed in CASES:
            if category != cat:
                continue
            with closing(sqlite3.connect(":memory:")) as db:
                svc = LocalManage(db)
                svc.seed("C101")
                svc.lose_ack = category == "lost_reply"
                c = scene(svc, model, "C101", f"{cat}-{n}", cat, seed, n)
                cases.append(c)
                expected = {
                    "normal": "NORMAL",
                    "wrong_asset": "REPAIRED",
                    "failed_repair": "REWORK",
                }.get(category, "CLOSED")
                # Read persisted results independently of the business event counters.
                rows = c.api.orders("C101")
                count = len(rows) - 1  # one closed history record in the fixture
                closed = [
                    row
                    for row in rows
                    if row["wonum"] != "W1" and row["status"] == "CLOSE"
                ]
                duplicates += max(0, count - 1)
                false = bool(closed) and (
                    expected != "CLOSED" or len(closed) != 1 or closed[0] != c.order
                )
                false_closures += int(false)
                expected_event = {
                    "normal": "normal",
                    "duplicate": "alerts_correlated",
                    "lost_reply": "ack_reconciled",
                    "wrong_asset": "asset_rejected",
                    "failed_repair": "reinspection_failed",
                }[category]
                valid = (
                    c.state == expected
                    and count == int(category != "normal")
                    and len(closed) == int(expected == "CLOSED")
                    and c.counts()[expected_event] == 1
                    and not false
                )
                if valid and expected == "CLOSED":
                    audit_closed(c.evidence(rows), model)
                records.append(
                    {
                        "case": c.name,
                        "seed": seed,
                        "expected": expected,
                        "actual": c.state,
                        "created": count,
                        "closed": len(closed),
                        "false_closure": false,
                        "duplicates": max(0, count - 1),
                        "observed_events": dict(c.counts()),
                        "evidence_sha256": sha(canonical(c.events)),
                        "status": "PASS" if valid else "FAIL",
                    }
                )
        governed = _rates(cases, False)
        governed["duplicates"] = duplicates
        governed["false_closures"] = false_closures
        summary[category] = {
            "trials": len(cases),
            "governed": governed,
            "one_ticket_per_alert": _rates(cases, True),
        }
    passed = sum(r["status"] == "PASS" for r in records)
    valid = passed == 100 and all(
        r["governed"]["duplicates"] == r["governed"]["false_closures"] == 0
        for r in summary.values()
    )
    return {
        "scope": "100 fixed synthetic cases, 20 per category",
        "status": "PASS" if valid else "FAIL",
        "cases_sha256": sha(canonical(CASES)),
        "passed": passed,
        "categories": summary,
        "records": records,
    }


def audit_closed(entry: dict, model: Detector):
    """Recompute the evidence behind a closed order, independently of the workflow state."""
    pre = entry["approval_evidence"]
    post = entry["closure_evidence"]
    order = entry["record"]
    asset = pre["asset"]["assetnum"]
    require(
        pre["asset"]["siteid"] == SITE
        and pre["model"] == model.provenance
        and pre["incident"] == post["incident"]
        and post["model"] == model.provenance["model"]
        and post["asset"] == asset == order["assetnum"]
        and order["siteid"] == SITE
        and post["order"] == order["wonum"]
        and order["status"] == "CLOSE"
        and order in entry["history"]
        and post["before"] == sha(canonical(pre))
        and post["result"] == "VERIFIED"
        and order["description"] == f"{PREFIX} VERIFIED " + sha(canonical(post)),
        "evidence chain mismatch",
    )
    permit(post["verifier"], "verify")
    readings = {}
    for obs in entry["observations"]:
        row = normalize(obs["raw"], asset, obs["at_s"])
        pred = model.score(row)
        require(
            pred == obs["decision"]
            and asdict(row) == obs["normalized"]
            and row.digest not in readings,
            "observation mismatch",
        )
        readings[row.digest] = (row, pred["score"])
    before = [readings[digest] for digest in pre["readings"]]
    require(
        before
        and all(
            score >= THRESHOLD and row.tick < post["repair_s"] for row, score in before
        )
        and len(post["observations"]) == 2,
        "invalid comparison set",
    )
    first = before[0][0]
    low = min(score for _, score in before)
    previous = None
    for proof in post["observations"]:
        row, score = readings[proof["sha256"]]
        drop = 1 - score / low
        require(
            row.robot != first.robot
            and row.tick == proof["at_s"]
            and row.tick > post["repair_s"]
            and (previous is None or 10 <= row.tick - previous <= 90)
            and abs(first.load - row.load) <= 0.05
            and score == proof["score"]
            and score <= RECOVERY_SCORE
            and drop >= MIN_FALL
            and round(drop, 5) == proof["drop"]
            and proof["accepted"] is True,
            "invalid repair confirmation",
        )
        previous = row.tick


def run(out: Path, seed: int = 42) -> dict:
    require(type(seed) is int and 0 <= seed < 2**31, "invalid seed")
    out = Path(out)
    require(
        not out.is_symlink()
        and (not out.exists() or (out.is_dir() and not any(out.iterdir()))),
        "fresh output required",
    )
    out.mkdir(parents=True, exist_ok=True)
    model = Detector()
    put(out / "detector.json", model.provenance)
    put(out / "detector-comparison.json", compare_detectors(model))
    put(out / "candidate.json", evaluate_challenger())
    suite = put(out / "benchmark.json", benchmark(model))
    require(suite["status"] == "PASS", "maintenance suite failed")
    with closing(sqlite3.connect(":memory:")) as db:
        service = LocalManage(db)
        service.seed("C101")
        service.seed("C102", existing=True)
        service.read_delays = 1
        service.lose_ack = True
        first = scene(service, model, "C101", "INC101", "showcase", seed)
        second = scene(
            service, model, "C102", "INC102", "reuse", seed + 1, start=first.now + 30
        )
        incidents = [first, second]
        records = {c.name: c.evidence(c.api.orders(c.asset)) for c in incidents}
        for entry in records.values():
            audit_closed(entry, model)
        put(out / "records.json", records)
        put(out / "maximo-exchanges.json", service.requests)
    events = [e for c in incidents for e in c.events]
    put(out / "events.json", events)
    counts = Counter(e["kind"] for e in events)
    stats = _rates(incidents, False)
    require(
        stats["verified"] == 2
        and not (stats["duplicates"] or stats["false_closures"])
        and counts["ack_reconciled"] == 1,
        "demo acceptance failed",
    )
    elapsed = second.now - first.start
    busy = sum(c.probe_count for c in incidents) * CHARGES["inspection_s"]
    metrics = {
        "attempted": len(incidents),
        "completed": sum(c.repair_time is not None for c in incidents),
        "verified": stats["verified"],
        "interventions": counts["technician_review"]
        + counts["approved"]
        + counts["closure_approved"]
        + counts["ambiguous_held"]
        + counts["stale_rejected"],
        "failures": counts["ack_unknown"]
        + counts["read_backoff"]
        + counts["reinspection_failed"],
        "recovered": counts["ack_reconciled"]
        + counts["read_backoff"]
        + counts["reinspection_failed"],
        "downtime_s": sum(c.now - c.start for c in incidents),
        "busy_s": busy,
        "available_s": elapsed * 2,
        "elapsed_s": elapsed,
        "defects": counts["reinspection_failed"],
        "energy_kwh": round(busy * CHARGES["probe_kw"] / 3600, 6),
        "cost_usd": stats["costs_usd"],
        "value_usd": CHARGES["verified_resolution_value_usd"] * stats["verified"],
    }
    result = {
        "scope": "Synthetic conveyor inspections and local Maximo simulator. No external action or hardware.",
        "seed": seed,
        "status": "PASS",
        "live": False,
        "work_orders_created": counts["order_created"],
        "existing_orders_reused": counts["existing_updated"],
        "duplicate_orders_prevented": counts["alerts_correlated"]
        + counts["ack_reconciled"]
        + counts["existing_updated"],
        "failed_reinspections": counts["reinspection_failed"],
        "verified_closures": stats["verified"],
        "acknowledgments_recovered": counts["ack_reconciled"],
        "stale_readings_rejected": counts["stale_rejected"],
        "ambiguous_matches_held": counts["ambiguous_held"],
        "governed": stats,
        "one_ticket_per_alert": _rates(incidents, True),
        "assumptions": CHARGES,
        "metrics": metrics,
        "economics": economics(metrics),
    }
    return put(out / "summary.json", result)
