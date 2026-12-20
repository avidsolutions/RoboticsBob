"""Adversarial checks and direct reconciliation of the two synthetic shifts."""

import base64
import csv
import json
import re
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path

from enterprise import warehouse as w
from enterprise.core import Mission, allocate, economics
from rb.common import canonical, sha


class TestTraffic(unittest.TestCase):
    def test_illegal_transition(self):
        for old, new in [
            ([33, 35], [34, 34]),  # two robots target one vertex
            ([33, 34], [34, 33]),  # edge swap
            ([33, 34], [34, 35]),  # tailgating
            ([34], [33]),  # reverse
            ([33], [35]),  # jump
            ([0], [0]),  # wall
            ([33, 33], [33, 34]),  # overlap at start
            ([33], []),
        ]:
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                w.validate_step(old, new)
        w.validate_step([33, 35], [34, 36])

    def test_closed_bays_and_slow_paths(self):
        self.assertTrue(all(len(d) == len(w.LINKS) for d in w.distances(True).values()))
        self.assertTrue(
            any(
                w.distances(True)[p][q] > w.distances()[p][q]
                for p in w.DOCKS
                for q in w.RACKS
            )
        )
        s = w.Shift(w.workload(), True)
        for b in s.bots:
            b.battery = w.THRESHOLD - 1
        s.disabled.add(w.CHARGERS[1])
        s.power()
        self.assertCountEqual(
            [b.target for b in s.bots if b.state == "charge"],
            set(w.CHARGERS) - s.disabled,
        )
        self.assertFalse(any(b.accepts(s.tape.orders[0]) for b in s.bots))

    def test_stop_at_reserve(self):
        s = w.Shift(w.workload(), True)
        s.bots[10].battery = w.RESERVE
        with self.assertRaisesRegex(ValueError, "operating reserve"):
            s.tick()

    def test_profile_advertisement_and_stale_roster(self):
        s = w.Shift(w.workload(), True)
        roster = s.discover()
        self.assertEqual(sum(r.max_payload_g == 25000 for r in roster), 10)
        task = Mission("tote-42", "transport", "zone-1", 17000, 50, 120)
        proposal = allocate(task, [s], 0)
        self.assertEqual(proposal["profile"], "sim-crate")
        self.assertFalse(proposal["physical_authorized"])
        self.assertEqual(allocate(task, [s], 11)["status"], "ESCALATE")
        self.assertEqual(
            allocate(replace(task, payload_g=26000), [s], 0)["status"], "ESCALATE"
        )

    def test_invalid_demand(self):
        for seed in (-1, True, "42", 2**31):
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                w.workload(seed)
        tape = w.workload()
        for updates in ({"mass_kg": 26}, {"rack": 0}, {"due": 0}, {"id": 1}):
            with self.subTest(change=updates), self.assertRaises(ValueError):
                w.Shift(
                    replace(
                        tape,
                        orders=(replace(tape.orders[0], **updates), *tape.orders[1:]),
                    ),
                    True,
                )


class TestCustody(unittest.TestCase):
    def setUp(self):
        self.order = w.Order(0, 0, 90, w.RACKS[1], 16, "SKU-02")
        self.m = w.Manifest([self.order])
        self.m.release(0, 0)
        self.light, self.bot = w.make_fleet()[:2]

    def load(self):
        self.m.assign(self.bot, 0, 0)
        self.bot.pos = self.order.rack
        self.m.pick(self.bot, 4)

    def deposit(self):
        self.load()
        self.bot.pos = w.DOCKS[0]
        self.m.deliver(self.bot, 10)

    def test_ineligible_payload_and_duplicate_dispatch(self):
        with self.assertRaises(ValueError):
            self.m.assign(self.light, 0, 0)
        self.m.assign(self.bot, 0, 0)
        with self.assertRaises(ValueError):
            self.m.assign(w.make_fleet()[4], 0, 1)
        self.m.cancel(self.bot, 2)
        with self.assertRaises(ValueError):
            self.m.assign(self.bot, 0, 1)
        self.m.assign(w.make_fleet()[4], 0, 2)
        self.assertTrue(self.m.tickets[0].reassigned)

    def test_cannot_reassign_loaded_tote(self):
        self.load()
        with self.assertRaises(ValueError):
            self.m.cancel(self.bot, 9)
        with self.assertRaises(ValueError):
            self.m.pick(self.bot, 5)
        with self.assertRaises(ValueError):
            self.m.deliver(self.bot, 6)
        with self.assertRaises(ValueError):
            self.m.receipt(0, self.order.sku, self.bot.id, 7)
        self.assertFalse(self.m.confirmed)

    def test_missing_shelf_stock(self):
        self.m.assign(self.bot, 0, 0)
        self.bot.pos = self.order.rack
        self.m.shelf["SKU-02"] = 0
        with self.assertRaisesRegex(ValueError, "no stock"):
            self.m.pick(self.bot, 4)
        self.assertFalse(self.m.debits)

    def test_sender_scan_seal_and_duplicate(self):
        self.deposit()
        for args in (("wrong", 1, 12), ("SKU-02", 2, 12), ("SKU-02", 1, 11)):
            with self.subTest(receipt=args), self.assertRaises(ValueError):
                self.m.receipt(0, *args)
        unit, owner = self.m.packing[0]
        for invalid in (
            replace(unit, serial=1),
            replace(unit, sku="wrong"),
            replace(unit, intact=False),
        ):
            self.m.packing[0] = (invalid, owner)
            with self.subTest(unit=invalid), self.assertRaises(ValueError):
                self.m.receipt(0, "SKU-02", 1, 12)
        self.assertFalse(self.m.confirmed)
        self.m.packing[0] = (unit, owner)
        self.assertTrue(self.m.receipt(0, "SKU-02", 1, 12))
        self.assertFalse(self.m.receipt(0, "SKU-02", 1, 13))
        with self.assertRaises(ValueError):
            self.m.release(0, 0)
        self.assertEqual(self.m.confirmed, {0})
        self.assertEqual(self.m.tickets[0].verified, 12)


class TestPairedShift(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = Path(tmp.name)
        cls.result = w.run(cls.out)
        cls.base = cls.result["baseline_metrics"]
        cls.new = cls.result["metrics"]

    def rows(self, filename):
        with (self.out / filename).open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def test_fixture_repeatability(self):
        self.assertFalse(self.result["physical_authorized"])
        self.assertEqual(
            self.result["tape_sha256"], sha(canonical(asdict(w.workload(42))))
        )
        self.assertNotEqual(w.workload(42), w.workload(43))
        self.assertEqual(w.Shift(w.workload(42), True).simulate(), self.new)
        with self.assertRaises(ValueError):
            w.run(self.out)

    def test_disruptions_and_recovery(self):
        events = json.loads((self.out / "events.json").read_text())
        self.assertCountEqual(
            [e["data"]["cause"] for e in events if e["kind"] == "disruption"],
            [k for _, _, k, _ in w.INCIDENTS],
        )
        for key in (
            "charge_ticks",
            "charger_reroutes",
            "dock_reroutes",
            "congestion_wait",
            "wms_retries",
            "stock_resolution_s",
        ):
            with self.subTest(counter=key):
                self.assertGreater(self.new[key], 0)
        self.assertTrue(self.new["outage_reassignment"])
        self.assertLess(self.new["outage_reassignment_s"], self.new["downtime_s"])
        self.assertEqual(self.new["recovered"], self.new["failures"] - 1)
        self.assertEqual(self.new["interventions"], 4)
        self.assertEqual(
            sum(e["kind"] == "order-verified" for e in events), self.new["verified"]
        )
        self.assertEqual(self.new["urgent_count"], 96)
        self.assertGreater(
            self.new["urgent_verified_by_cutoff"],
            self.base["urgent_verified_by_cutoff"],
        )
        self.assertLess(self.new["missed_per_1000"], self.base["missed_per_1000"])

    def test_order_log_reconciles_for_each_policy(self):
        for prefix, m in (("", self.new), ("baseline_", self.base)):
            with self.subTest(policy=prefix):
                rows = self.rows(prefix + "orders.csv")
                self.assertEqual(len(rows), 1000)
                self.assertEqual(len({r["order"] for r in rows}), 1000)
                self.assertEqual(
                    sum(bool(r["delivered_s"]) for r in rows), m["completed"]
                )
                self.assertEqual(
                    sum(bool(r["verified_s"]) for r in rows), m["verified"]
                )
                self.assertEqual(
                    sum(r["on_time"] == "False" for r in rows), m["missed_per_1000"]
                )
                self.assertEqual(
                    sum(r["due_s"] != r["original_due_s"] for r in rows), 36
                )
                self.assertEqual(rows[997]["receipt_attempts"], "2")
                self.assertEqual(rows[998]["status"], "confirmed")
                self.assertEqual(rows[999]["status"], "damage-hold")
                self.assertEqual(rows[999]["verified_s"], "")
                waits = sorted(
                    int(r["first_assigned_s"] or 28800) - int(r["released_s"])
                    for r in rows
                )
                self.assertEqual(waits[949], m["p95_wait_s"])
                fleet = self.rows(prefix + "fleet.csv")
                self.assertEqual(len(fleet), 30)
                self.assertAlmostEqual(
                    sum(float(b["energy_kwh"]) for b in fleet), m["energy_kwh"]
                )
                self.assertGreaterEqual(min(float(b["minimum_wh"]) for b in fleet), 35)

    def test_replay_all_steps_have_exclusive_cells(self):
        source = (self.out / "replay.html").read_text()
        data = json.loads(re.search(r"const data=(.*);", source).group(1))
        for key, m in (("adaptive", self.new), ("baseline", self.base)):
            frames = base64.b64decode(data[key]["frames"])
            self.assertEqual(len(frames), 2880 * 30 * 4)
            prev = list(w.PADS)
            for t in range(2880):
                pos = [
                    frames[i] + w.W * frames[i + 1]
                    for i in range(t * 120, t * 120 + 120, 4)
                ]
                w.validate_step(prev, pos)
                prev = pos
            self.assertEqual(
                data[key]["totals"][-1][:2], [m["completed"], m["verified"]]
            )

    def test_costs_and_stock_accounting(self):
        for m in (self.new, self.base):
            total = (
                8 * 30 * 3.25 + 0.16 * m["energy_kwh"] + 36 * m["human_labor_s"] / 3600
            )
            self.assertEqual(round(total, 2), m["operating_cost_usd"])
            total += 7.50 * m["late_orders"] + 15 * (1000 - m["verified"])
            self.assertEqual(round(total, 2), m["cost_usd"])
            self.assertEqual(
                economics(m)["cost_per_verified_usd"], m["cost_per_verified_usd"]
            )
            self.assertEqual(
                m["verified"]
                + m["pending_receipts"]
                + m["in_transit"]
                + m["awaiting_pick"],
                1000,
            )

    def test_regression_gate_rejects_faster_but_worse(self):
        self.assertTrue(self.result["guardrails"]["accepted"])
        for key in (
            "damages",
            "human_labor_s",
            "stock_variance_units",
            "unresolved_stock",
        ):
            bad = {**self.new, key: self.base[key] + 1}
            with self.subTest(regression=key):
                self.assertFalse(w.guardrails(self.base, bad)["accepted"])
        self.assertFalse(
            w.guardrails(self.base, {**self.new, "damages": 0})["accepted"]
        )

    def test_benchmark_retains_both_arms(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            with self.assertRaises(ValueError):
                w.benchmark(path, [42, 42])
            result = w.benchmark(path, [42])
            self.assertTrue(result["guardrails_accepted"])
            self.assertEqual(
                json.loads((path / "shifts.json").read_text())[0]["metrics"], self.new
            )
            self.assertEqual(
                result["mean_per_shift"]["late_per_1000"]["delta"],
                self.new["late_orders"] - self.base["late_orders"],
            )
