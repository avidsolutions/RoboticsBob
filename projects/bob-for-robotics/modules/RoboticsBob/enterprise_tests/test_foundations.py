"""Contracts for the shared identity, economics, allocation and journal layers."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from enterprise.core import (
    DOMAIN,
    Identities,
    Mission,
    Principal,
    Robot,
    allocate,
    authorize,
    economics,
    investment,
    verify_review,
)
from enterprise.ledger import GENESIS, Journal, event, publish
from enterprise.registry import (
    ProfileAdapter,
    lookup,
    profiles,
    proposal,
    scenarios,
    verify_evidence,
)
from rb.common import canonical, sha


class TestReview(unittest.TestCase):
    def setUp(self):
        self.keys = {
            actor: Ed25519PrivateKey.generate() for actor in ("Dee", "Lee", "Sam")
        }
        self.trust = [
            {
                "name": actor,
                "role": role,
                "public_hex": self.keys[actor].public_key().public_bytes_raw().hex(),
            }
            for actor, role in (("Dee", "verifier"), ("Lee", "approver"))
        ]
        self.revision = sha(b"example simulation report")
        self.pair = {
            "verify": self.sign("Dee", "verify", 100),
            "approve": self.sign("Lee", "approve", 101),
        }

    def sign(self, actor, action, issued, **kwargs):
        claim = {
            "scope": "simulation-report",
            "nonce": "grant-" + actor,
            "revision": self.revision,
            "actor": actor,
            "action": action,
            "issued": issued,
            "expires": 200,
            **kwargs,
        }
        signature = self.keys[actor].sign(DOMAIN + canonical(claim)).hex()
        return {"claim": claim, "signature": signature}

    def check(self, review):
        return verify_review(self.trust, review, self.revision, 110)

    def test_exact_attestation_is_report_only(self):
        result = self.check(self.pair)
        self.assertEqual(result["scope"], "simulation-report")
        self.assertEqual(result["reviewed_revision"], self.revision)
        self.assertEqual(result["receipt"], sha(canonical(self.pair)))
        self.assertIs(result["physical_authorized"], False)
        self.assertEqual(self.check(self.pair), result)
        with self.assertRaises(ValueError):
            verify_review(self.trust, self.pair, sha(b"other report"), 110)

    def test_duties_denied_by_default(self):
        authorize("verifier", "verify")
        for role, action in (
            ("technician", "verify"),
            ("approver", "close"),
            ("verifier", "approve"),
            ("root", "assign"),
            ("supervisor", "execute"),
            (None, "verify"),
        ):
            with self.subTest(role=role), self.assertRaises(PermissionError):
                authorize(role, action)
        for actor in ("Dee", "Sam"):
            with self.subTest(actor=actor), self.assertRaises(PermissionError):
                self.check({**self.pair, "approve": self.sign(actor, "approve", 101)})

    def test_duplicate_key_or_identity_invalidates_trust(self):
        a, b = [Principal(**item) for item in self.trust]
        for roster in (
            [],
            [a, a],
            [a, replace(b, public_hex=a.public_hex)],
            [a, replace(b, role="admin")],
            [replace(a, public_hex="malformed")],
        ):
            with self.assertRaises(ValueError):
                Identities(roster)

    def test_valid_signatures_do_not_override_policy(self):
        with self.assertRaises(ValueError):
            self.check({"verify": self.pair["verify"]})
        for grant in (
            self.sign("Lee", "approve", 99),
            self.sign("Lee", "approve", 111),
            self.sign("Lee", "approve", 101, expires=110),
            self.sign("Lee", "approve", 101, expires=3702),
            self.sign("Lee", "approve", 101, nonce="grant-Dee"),
            self.sign("Lee", "approve", 101, scope="work-order"),
            self.sign("Lee", "approve", 101, physical_authorized=True),
        ):
            with self.assertRaises(ValueError):
                self.check({**self.pair, "approve": grant})

    def test_signed_receipt_cannot_be_substituted(self):
        row = self.pair["approve"]
        for changed in (
            {**row, "signature": self.pair["verify"]["signature"]},
            {**row, "claim": {**row["claim"], "expires": 201}},
        ):
            with self.assertRaises(PermissionError):
                self.check({**self.pair, "approve": changed})


class TestEconomics(unittest.TestCase):
    def setUp(self):
        self.output = {
            "attempted": 10,
            "completed": 9,
            "verified": 8,
            "interventions": 2,
            "failures": 4,
            "recovered": 3,
            "defects": 1,
            "downtime_s": 20,
            "busy_s": 2700,
            "available_s": 3600,
            "elapsed_s": 1800,
            "energy_kwh": 2.0,
            "cost_usd": 64,
            "value_usd": 80,
        }

    def test_verified_denominator_and_concurrent_capacity(self):
        row = economics(self.output)
        expected = {
            "unverified_completions": 1,
            "completion_pct": 90,
            "verified_pct": 80,
            "interventions_per_100": 20,
            "recovery_pct": 75,
            "utilization_pct": 75,
            "verified_per_hour": 16,
            "defects_per_100_attempts": 10,
            "kwh_per_verified": 0.25,
            "cost_per_verified_usd": 8,
            "modeled_net_usd": 16,
            "modeled_operating_return_pct": 25,
        }
        for key, value in expected.items():
            self.assertEqual(row[key], value, key)

    def test_empty_workload_has_no_fabricated_percentages(self):
        row = economics({**dict.fromkeys(self.output, 0), "elapsed_s": 10})
        for key in (
            "completion_pct",
            "verified_pct",
            "utilization_pct",
            "recovery_pct",
            "cost_per_verified_usd",
            "modeled_operating_return_pct",
            "kwh_per_verified",
        ):
            self.assertIsNone(row[key], key)
        self.assertEqual(row["verified_per_hour"], 0)

    def test_inconsistent_and_nonfinite_inputs(self):
        with self.assertRaises(ValueError):
            economics({})
        for key, value in (
            ("verified", 10),
            ("completed", 11),
            ("recovered", 5),
            ("busy_s", 3601),
            ("elapsed_s", 0),
            ("defects", True),
            ("energy_kwh", float("nan")),
            ("value_usd", float("inf")),
            ("cost_usd", -1),
            ("attempted", 10.5),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                economics({**self.output, key: value})

    def test_positive_and_negative_investment_cases(self):
        positive = investment(
            reviews=100, minutes=6, wage=50, realization=0.5, support=1000, setup=4000
        )
        self.assertEqual(positive["annual_hours"], 120)
        self.assertEqual(positive["annual_net_usd"], 2000)
        self.assertEqual(positive["payback_years"], 2)
        self.assertEqual(positive["year_one_roi_pct"], -50)
        self.assertIsNone(investment(realization=0)["payback_years"])
        self.assertIsNone(investment(reviews=0)["break_even_fraction"])
        self.assertIsNone(investment(setup=0)["year_one_roi_pct"])
        with self.assertRaises(ValueError):
            investment(realization=1.5)


class TestCapabilityContracts(unittest.TestCase):
    def setUp(self):
        self.task = Mission("case-7", "inspect", "z1", 2500, 20, 120)
        self.mobile = {
            "id": "A",
            "tasks": ["inspect"],
            "area": "z1",
            "capacity_kg": 2.5,
            "charge_wh": 32,
            "min_wh": 12,
            "linked": True,
            "seen_s": 90,
        }
        self.cell = {
            "unit": "B",
            "program": "inspect",
            "station": "z1",
            "rating_g": 2500,
            "budget": [45, 5],
            "health": 1,
            "ts": 100,
        }

    def test_boundary_conditions_and_fallback(self):
        mobile = ProfileAdapter("mobile-v1", [self.mobile])
        cell = ProfileAdapter("cell-v1", [self.cell])
        self.assertEqual(mobile.discover()[0].max_payload_g, 2500)
        for adapters in ([mobile, cell], [cell, mobile]):
            plan = allocate(self.task, adapters, 100)
            self.assertEqual(plan["robot"], "B")
            self.assertEqual(plan["post_reserve_wh"], 20)
            self.assertIs(plan["physical_authorized"], False)
        self.cell["health"] = 0
        backup = allocate(self.task, [cell, mobile], 100)
        self.assertEqual(backup["robot"], "A")
        self.assertEqual(backup["post_reserve_wh"], 0)
        self.mobile["linked"] = False
        self.assertEqual(allocate(self.task, [cell, mobile], 100)["status"], "ESCALATE")

    def test_ineligible_and_stale_robots(self):
        for update in (
            {"seen_s": 89},
            {"seen_s": 101},
            {"capacity_kg": 2.499},
            {"area": "z2"},
            {"tasks": ["pack"]},
            {"charge_wh": 31},
            {"linked": False},
        ):
            with self.subTest(change=update):
                unit = ProfileAdapter("mobile-v1", [{**self.mobile, **update}])
                result = allocate(self.task, [unit], 100)
                self.assertEqual(result["status"], "ESCALATE")
                self.assertIs(result["physical_authorized"], False)

    def test_bad_mission_and_duplicate_roster(self):
        unit = ProfileAdapter("mobile-v1", [self.mobile])
        for fields in (
            {"environment": "live"},
            {"deadline_s": 100},
            {"payload_g": -1},
            {"capability": "bad value"},
            {"demand_wh": 0},
            {"demand_wh": True},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                allocate(replace(self.task, **fields), [unit], 100)
        with self.assertRaises(ValueError):
            allocate(self.task, [unit, unit], 100)
        with self.assertRaises(ValueError):
            allocate(self.task, [unit], -1)

    def test_reject_malformed_vendor_packets(self):
        for profile in (
            ProfileAdapter("unregistered", []),
            ProfileAdapter("mobile-v1", [{**self.mobile, "linked": 1}]),
            ProfileAdapter("mobile-v1", [{**self.mobile, "tasks": "inspect"}]),
            ProfileAdapter("mobile-v1", [{**self.mobile, "capacity_kg": float("nan")}]),
            ProfileAdapter("mobile-v1", [{**self.mobile, "charge_wh": -1}]),
            ProfileAdapter("cell-v1", [{**self.cell, "health": True}]),
            ProfileAdapter("cell-v1", [{**self.cell, "budget": [42]}]),
            ProfileAdapter("cell-v1", [{**self.cell, "rating_g": -1}]),
            ProfileAdapter("cell-v1", [{**self.cell, "operator": "extra"}]),
        ):
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                allocate(self.task, [profile], 100)

    def test_untyped_skills_cannot_match_substrings(self):
        unit = Robot("A", "cell-v1", "uninspect", "z1", 3000, 100, 1, "ready", 100)
        adapter = Mock()
        adapter.discover.return_value = (unit,)
        with self.assertRaises(ValueError):
            allocate(self.task, [adapter], 100)


class TestAssignmentEvidence(unittest.TestCase):
    def setUp(self):
        self.profile = lookup("fleet")
        self.assignment = {
            "case": "fleet",
            "record": "r7",
            "mission": "m7",
            "object": "p7",
            "actor": "a7",
            "checker": "q7",
        }
        self.packet = {
            **self.assignment,
            "readback": "p7",
            "completed": True,
            "ack": True,
            "defect": False,
            "review": True,
            "sequence": 100,
            "inspected": 400,
            "unit": self.profile["gate"]["unit"],
            "value": self.profile["gate"]["pass"],
        }

    def check(self, **changes):
        return verify_evidence(
            self.profile, {**self.packet, **changes}, assignment=self.assignment
        )

    def test_catalog_coverage_and_reassignment(self):
        catalog = profiles()
        self.assertEqual(
            sorted(p["number"] for p in catalog.values()), list(range(1, 26))
        )
        with self.assertRaises(ValueError):
            lookup("unknown")
        self.assertNotEqual(
            proposal(self.profile)["robot"],
            proposal(self.profile, offline=True)["robot"],
        )
        runs, traces = scenarios()
        self.assertEqual(len(runs), 25 * 9)
        self.assertEqual({row["subject"] for row in traces}, set(catalog))
        for row in runs:
            result = row["evidence"]
            self.assertEqual(
                result["status"],
                "VERIFIED_SIMULATION" if row["variant"] == "nominal" else "HOLD",
            )
            self.assertIs(result["physical_authorized"], False)

    def test_assignment_is_bound_even_if_wrong_object_matches_itself(self):
        good = self.check()
        self.assertEqual(good["status"], "VERIFIED_SIMULATION")
        self.assertEqual(good["evidence_sha256"], sha(canonical(self.packet)))
        for change in (
            {"object": "p8", "readback": "p8"},
            {"actor": "a8"},
            {"checker": "q8"},
            {"record": "r8"},
            {"mission": "m8"},
        ):
            with self.subTest(change=change):
                self.assertIn("assignment mismatch", self.check(**change)["issues"])
        with self.assertRaises(ValueError):
            verify_evidence(self.profile, self.packet, assignment={})

    def test_all_reasons_survive_disposition(self):
        result = self.check(
            completed=False,
            defect=True,
            review=False,
            ack=False,
            inspected=401,
            checker="a7",
            readback="p9",
            value=self.profile["gate"]["fail"],
        )
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(result["next"], self.profile["recovery"])
        self.assertEqual(
            set(result["issues"]),
            {
                "assignment mismatch",
                "wrong asset",
                "task incomplete",
                "self verification",
                "missing acknowledgment",
                "review pending",
                "stale evidence",
                "defect unresolved",
                "quality gate",
            },
        )
        self.assertIn("stale evidence", self.check(inspected=100)["issues"])

    def test_shape_units_and_flag_types_are_strict(self):
        for fields in (
            {"case": "other"},
            {"unit": "kg"},
            {"ack": 1},
            {"sequence": False},
            {"extra": None},
            {"value": float("nan")},
            {"object": "bad reference"},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.check(**fields)


class TestJournal(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.out = Path(workspace.name)
        self.path = self.out / "events.db"
        self.row = {
            "actor": "QA",
            "kind": "verified",
            "subject": "bin-7",
            "data": {"observed_s": 99},
        }
        self.other = {**self.row, "subject": "bin-8"}
        self.sinks = ("WMS", "ERP")

    def test_event_identity_is_stream_plus_ordinal(self):
        first = event("fleet", 0, self.row)
        self.assertEqual(first["id"], sha(canonical(["fleet", 0])))
        self.assertEqual(first["data"], self.row)
        self.assertEqual(first["specversion"], "1.0")
        self.assertEqual(first["id"], event("fleet", 0, self.other)["id"])
        self.assertNotEqual(first["id"], event("fleet", 1, self.row)["id"])
        self.assertNotEqual(first["id"], event("cell", 0, self.row)["id"])
        for source, index in (("fleet", -1), ("fleet", True), ("a.b", 0)):
            with self.assertRaises(ValueError):
                event(source, index, self.row)

    def test_payload_bounds_and_nested_sensitive_fields(self):
        deep = []
        for _ in range(16):
            deep = [deep]
        for value in (
            {"nested": [{"api_key": "placeholder"}]},
            {"Authorization": "example"},
            "Bearer placeholder",
            ({"password": "example"},),
            deep,
            float("inf"),
            "x" * 4097,
            ["x" * 4000] * 18,
        ):
            with self.assertRaises(ValueError):
                event("fleet", 0, {**self.row, "data": {"items": value}})
        for update in (
            {"actor": ""},
            {"kind": "x\n"},
            {"subject": "x" * 161},
            {"data": []},
        ):
            with self.assertRaises(ValueError):
                event("fleet", 0, {**self.row, **update})

    def test_batch_failure_rolls_back_events_and_destinations(self):
        with Journal(self.path) as journal:
            for sinks in ([], ["ERP", "ERP"], ["UNCONFIGURED"]):
                with self.assertRaises(ValueError):
                    journal.ingest("fleet", [self.row], sinks)
            with self.assertRaises(ValueError):
                journal.ingest("fleet", [self.row, {"incomplete": True}], self.sinks)
            empty = journal.inspect(head=GENESIS)
            self.assertEqual(empty["event_count"], 0)
            self.assertEqual(empty["pending"], 0)
            self.assertEqual(journal.flush(), 0)

    def test_replay_distinguishes_exact_extension_and_conflict(self):
        with Journal(self.path) as journal:
            self.assertEqual(journal.ingest("fleet", [self.row], self.sinks), 1)
            tip = journal.inspect()["tip"]
            self.assertEqual(journal.ingest("fleet", [self.row], self.sinks[::-1]), 0)
            for replacement, targets in ((self.other, self.sinks), (self.row, ["WMS"])):
                with self.assertRaises(ValueError):
                    journal.ingest("fleet", [replacement], targets)
                self.assertEqual(journal.inspect(head=tip)["pending"], 2)
            self.assertEqual(
                journal.ingest("fleet", [self.row, self.other], self.sinks), 1
            )
            with self.assertRaises(ValueError):
                journal.inspect(head=tip)
            self.assertEqual(journal.inspect()["pending"], 4)

    def test_lost_acknowledgment_reconciles_after_restart(self):
        with Journal(self.path) as journal:
            journal.ingest("fleet", [self.row, self.other], self.sinks)
            self.assertEqual(journal.flush(lose_first=True), 4)
            first = journal.inspect()
            self.assertEqual((first["pending"], first["confirmed"]), (1, 3))
            self.assertEqual(first["destinations"], {"ERP": 2, "WMS": 2})
        with Journal(self.path) as journal:
            self.assertEqual(
                journal.ingest("fleet", [self.row, self.other], self.sinks), 0
            )
            self.assertEqual(journal.flush(), 1)
            self.assertEqual(journal.flush(), 0)
            after = journal.inspect(head=first["tip"])
            self.assertEqual((after["pending"], after["confirmed"]), (0, 4))
            self.assertEqual(after["destinations"], first["destinations"])
            attempts = journal.db.execute(
                "SELECT attempts FROM outbox ORDER BY attempts"
            ).fetchall()
            self.assertEqual(attempts, [(1,), (1,), (1,), (2,)])

    def test_conflicting_receipt_stays_unconfirmed(self):
        with Journal(self.path) as journal:
            journal.ingest("fleet", [self.row], ["WMS"])
            journal.flush(lose_first=True)
            with journal.db:
                journal.db.execute("UPDATE receipts SET digest=?", (GENESIS,))
            with self.assertRaises(ValueError):
                journal.flush()
            with self.assertRaises(ValueError):
                journal.inspect()
            self.assertEqual(
                journal.db.execute("SELECT sent,attempts FROM outbox").fetchone(),
                (0, 1),
            )

    def test_detect_content_chain_and_projection_tampering(self):
        checks = (
            ("UPDATE events SET data=?", (canonical(event("fleet", 0, self.other)),)),
            ("UPDATE events SET prev=?", ("a" * 64,)),
            ("UPDATE events SET hash=?", (GENESIS,)),
            ("UPDATE outbox SET sink='MES'", ()),
            ("UPDATE outbox SET sent=2", ()),
            ("UPDATE outbox SET attempts=0", ()),
            ("DELETE FROM receipts", ()),
            ("INSERT INTO receipts SELECT 'MES',id,digest FROM receipts", ()),
        )
        for i, (statement, args) in enumerate(checks):
            with (
                self.subTest(statement=statement),
                Journal(self.out / f"attack-{i}.db") as journal,
            ):
                journal.ingest("fleet", [self.row], ["WMS"])
                journal.flush()
                with journal.db:
                    journal.db.execute(statement, args)
                with self.assertRaises(ValueError):
                    journal.inspect()

    def test_pinned_tip_detects_clean_suffix_removal(self):
        with Journal(self.path) as journal:
            journal.ingest("fleet", [self.row, self.other], self.sinks)
            expected = journal.inspect()["tip"]
            with journal.db as db:
                db.execute(
                    "DELETE FROM outbox WHERE id IN (SELECT id FROM events WHERE seq=2)"
                )
                db.execute("DELETE FROM events WHERE seq=2")
            self.assertEqual(journal.inspect()["event_count"], 1)
            with self.assertRaises(ValueError):
                journal.inspect(head=expected)

    def test_publish_exports_one_canonical_record_per_event(self):
        result = publish(
            self.out,
            {"fleet": ([self.row], self.sinks), "cell": ([self.other], ["MES"])},
        )
        self.assertIs(result["lost_reply_recovered"], True)
        self.assertEqual(
            (result["event_count"], result["confirmed"], result["pending"]), (2, 3, 0)
        )
        exported = self.out / "events.ndjson"
        self.assertEqual(
            [json.loads(row) for row in exported.read_bytes().splitlines()],
            [event("fleet", 0, self.row), event("cell", 0, self.other)],
        )
        with Journal(self.out / "journal.sqlite3") as journal:
            journal.inspect(head=result["tip"])
            with self.assertRaises(FileExistsError):
                journal.export(exported)

    def test_reject_symlink_database(self):
        target = self.out / "unrelated"
        target.write_bytes(b"original")
        self.path.symlink_to(target)
        with self.assertRaises(ValueError):
            Journal(self.path)
        self.assertEqual(target.read_bytes(), b"original")
