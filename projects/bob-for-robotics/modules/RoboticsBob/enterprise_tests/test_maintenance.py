"""Offline workflow, detector and object-structure contract regression tests."""

import json
import random
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from enterprise.maintenance import Incident, audit_closed, run
from enterprise.maintenance_sensors import FEEDS, SITE, Detector, normalize, simulate
from enterprise.maximo import (
    Hold,
    LocalManage,
    Maximo,
    Request,
    Response,
    ReviewedGateway,
    change,
    grant_bytes,
    query,
    validate_request,
)
from rb.common import canonical, sha

ASSET = "C101"


class Inspection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Detector()

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.svc = LocalManage(self.db)
        self.svc.seed(ASSET)
        self.c = Incident(self.svc, self.model, "T01", ASSET)

    def read(self, level=0, source=1):
        self.c.wait(15)
        return simulate(random.Random(42), ASSET, FEEDS[source], self.c.now, level)

    def pending(self):
        self.c.inspect(self.read(1, 0))
        return self.c.request("plan_1")

    def repaired(self):
        self.c.approve("approve_1", self.pending())
        self.c.repair("tech_1")

    def test_units_and_exact_schema(self):
        a = normalize(self.read(1, 0), ASSET, self.c.now)
        raw = self.read(1)
        b = normalize(raw, ASSET, self.c.now)
        self.assertAlmostEqual(a.vibration_mm_s, b.vibration_mm_s)
        self.assertAlmostEqual(a.temp_c, b.temp_c)
        for edit in (
            {"alias": "conveyor"},
            {"tag": "C102"},
            {"site": "OTHER"},
            {"velocity_mm_s": 1},
            {"velocity_m_s": float("nan")},
            {"tick": self.c.now + 1},
            {"tick": 0},
            {"tick": True},
        ):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                normalize({**raw, **edit}, ASSET, self.c.now)

    def test_duplicate_reading_survives_new_handler(self):
        row = self.read(1, 0)
        self.c.inspect(row)
        other = Incident(self.svc, self.model, "T02", ASSET, start=self.c.now)
        other.inspect(row)
        self.assertEqual(other.counts()["capture_replay"], 1)
        self.assertEqual(other.state, "INSPECT")

    def test_contradictory_classification_is_held(self):
        self.c.inspect(self.read(1, 0))
        with self.assertRaises(Hold):
            self.c.inspect(self.read())
        with self.assertRaises(ValueError):
            self.c.request("plan_1")

    def test_approval_has_separate_identity_expiry_and_scope(self):
        digest = self.pending()
        with self.assertRaises(PermissionError):
            self.c.approve("plan_1", digest)
        with self.assertRaises(ValueError):
            self.c.approve("approve_1", "0" * 64)
        self.c.wait(91)
        with self.assertRaises(ValueError):
            self.c.approve("approve_1", digest)
        self.assertFalse(
            [r for r in self.svc.requests if r["request"]["method"] == "POST"]
        )

    def test_independent_fresh_reinspection(self):
        self.repaired()
        data = self.read()
        with self.assertRaises(PermissionError):
            self.c.verify("tech_1", data)
        for row in (
            self.read(0, 0),
            {**data, "tick": self.c.repair_time - 1},
            {**data, "load": 0.4},
            {**data, "alias": "south-conveyor"},
            {**data, "alias": "conveyor"},
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.c.verify("verify_1", row)
        self.c.verify("verify_1", data)
        with self.assertRaises(ValueError):
            self.c.verify("verify_1", data)
        with self.assertRaises(ValueError):
            self.c.close("close_1", "0" * 64)
        self.assertEqual(self.c.order["status"], "INPRG")

    def test_failed_second_sample_requires_new_repair(self):
        self.repaired()
        self.c.verify("verify_1", self.read())
        self.c.verify("verify_1", self.read(1))
        self.assertEqual(self.c.state, "REWORK")
        self.assertIn("REWORK", self.c.order["description"])
        with self.assertRaises(ValueError):
            self.c.verify("verify_1", self.read())
        self.c.repair("tech_1")
        self.assertFalse(self.c.proofs)
        self.assertIsNone(self.c.report)

    def test_closure_constraints(self):
        self.repaired()
        for _ in range(2):
            self.c.verify("verify_1", self.read())
        digest = sha(canonical(self.c.report))
        for actor in ("approve_1", "verify_1", "tech_1"):
            with self.assertRaises(PermissionError):
                self.c.close(actor, digest)
        with self.assertRaises(ValueError):
            self.c.close("close_1", "0" * 64)
        self.c.wait(91)
        with self.assertRaises(ValueError):
            self.c.close("close_1", digest)
        self.assertEqual(self.c.order["status"], "INPRG")

    def test_simulator_detects_status_conflict(self):
        self.repaired()
        for _ in range(2):
            self.c.verify("verify_1", self.read())
        self.db.execute("UPDATE work SET rev=rev+1")
        with self.assertRaises(Hold):
            self.c.close("close_1", sha(canonical(self.c.report)))
        self.assertEqual(self.c.state, "RECONCILING")
        self.assertFalse(self.c.counts()["closure_confirmed"])

    def test_lost_response_and_persisted_idempotence(self):
        self.svc.lose_ack = True
        self.repaired()
        self.assertEqual(self.c.counts()["ack_reconciled"], 1)
        record = self.c.api.record(ASSET, "DETECTED", self.c.pre_digest, None)
        self.assertEqual(record, self.c.order)
        request = change(SITE, ASSET, "DETECTED", self.c.pre_digest)
        self.assertEqual(LocalManage(self.db)(request).code, 409)
        self.assertEqual(
            len([r for r in self.svc.requests if r["request"]["method"] == "POST"]), 1
        )

    def test_write_timeout_before_commit_does_not_repost(self):
        attempts = []

        def send(req):
            if req.method == "POST":
                attempts.append(req)
                raise TimeoutError()
            return self.svc(req)

        self.c.api.send = send
        digest = self.pending()
        with self.assertRaises(Hold):
            self.c.approve("approve_1", digest)
        with self.assertRaises(ValueError):
            self.c.approve("approve_1", digest)
        self.assertEqual(len(attempts), 1)
        self.assertEqual(self.c.state, "RECONCILING")

    def test_read_backoff_bounded(self):
        self.svc.read_delays = 3
        with self.assertRaises(Hold):
            self.c.api.asset(ASSET)
        self.assertEqual(self.c.now - self.c.start, 3)
        self.assertEqual(self.c.counts()["read_backoff"], 2)

    def test_ambiguous_or_foreign_active_history_needs_planner(self):
        self.repaired()
        for orders in (
            [self.c.order, self.c.order],
            [{**self.c.order, "description": "Other service"}],
        ):
            with self.assertRaises(Hold):
                Maximo.eligible(orders)
        stale = change(SITE, ASSET, "REWORK", "1" * 64, self.c.order)
        self.db.execute("UPDATE work SET rev=rev+1")
        self.assertEqual(self.svc(stale).code, 409)

    def test_malformed_partial_or_misdirected_reply(self):
        for body in (
            b'{"member":[],"member":[]}',
            b'{"member":[],"responseInfo":{"nextPage":"more"}}',
            b'{"member":[{"siteid":"ELSE","assetnum":"C101"}]}',
            b'{"member":[],"responseInfo":{"totalCount":1}}',
        ):
            self.c.api.send = lambda req, body=body: Response(200, body)
            with self.assertRaises(ValueError):
                self.c.api.orders(ASSET)

    def test_only_bounded_request_shapes(self):
        with self.assertRaises(ValueError):
            query(SITE, 'C101" or "')
        req = change(SITE, ASSET, "DETECTED", "a" * 64)
        validate_request(req)
        for broken in (
            replace(req, path="https://other.test/"),
            replace(req, headers=req.headers + req.headers),
            replace(
                req, payload=canonical({**req.packet()["body"], "status": "CLOSE"})
            ),
            Request("DELETE", "/", ()),
        ):
            with self.assertRaises(ValueError):
                validate_request(broken)

    def test_exact_single_use_grant_before_dispatch(self):
        key = Ed25519PrivateKey.generate()
        req = query(SITE, ASSET)

        def gateway(expiry):
            sig = key.sign(grant_bytes("STAGING", req, expiry))
            return ReviewedGateway(
                "STAGING",
                key.public_key().public_bytes_raw(),
                lambda: 100,
                lambda _: (expiry, sig),
                self.svc,
                self.db,
            )

        for bad in (100, 401):
            with self.assertRaises(PermissionError):
                gateway(bad)(req)
        with self.assertRaises(PermissionError):
            gateway(150)(query(SITE, ASSET, True))
        self.assertEqual(len(self.svc.requests), 0)
        self.assertEqual(gateway(150)(req).code, 200)
        with self.assertRaises(PermissionError):
            gateway(150)(req)
        self.assertEqual(len(self.svc.requests), 1)

    def test_full_replay_acceptance_and_tamper_check(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            summary = run(out)
            with self.assertRaises(ValueError):
                run(out)
            self.assertEqual(json.loads((out / "summary.json").read_text()), summary)
            self.assertEqual(summary["verified_closures"], 2)
            self.assertEqual(summary["existing_orders_reused"], 1)
            self.assertEqual(summary["governed"]["duplicates"], 0)
            self.assertEqual(summary["one_ticket_per_alert"]["duplicates"], 3)
            self.assertEqual(summary["governed"]["per_confirmed_usd"], 32.30)
            result = json.loads((out / "benchmark.json").read_text())
            self.assertEqual(result["passed"], 100)
            self.assertEqual(
                result["cases_sha256"],
                "79a918e653b74dc4acb4b29e1f1e3d7d4e412186ef08751fec25a3e837ae5339",
            )
            self.assertEqual(len(result["categories"]), 5)
            for category, group in result["categories"].items():
                self.assertEqual(group["trials"], 20)
                self.assertEqual(group["governed"]["duplicates"], 0)
                self.assertEqual(group["governed"]["false_closures"], 0)
                if category in ("wrong_asset", "failed_repair"):
                    self.assertEqual(group["governed"]["unresolved"], 20)
            methods = json.loads((out / "detector-comparison.json").read_text())[
                "methods"
            ]
            for method in methods.values():
                self.assertEqual(method["evaluation_roc_false_alarms"], 10)
                self.assertEqual(method["calibration_false_alarms"], 10)
            self.assertFalse(methods["conditioned"]["frozen_budget_met"])
            entry = json.loads((out / "records.json").read_text())["INC101"]
            audit_closed(entry, self.model)
            entry["observations"][-1]["raw"]["temperature_k"] += 5.0
            with self.assertRaises(ValueError):
                audit_closed(entry, self.model)
