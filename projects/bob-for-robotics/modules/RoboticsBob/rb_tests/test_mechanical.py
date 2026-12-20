"""Executable acceptance criteria for the offline mechanical subsystem."""

import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from rb import mechanical as m
from rb.cad_inventory import reconcile
from rb.cad_tools import _dims, check
from rb.common import sha

SPEC = {
    "name": "PicoSCARA",
    "payload_g": 10,
    "link1_mm": 120,
    "link2_mm": 100,
    "cube_mm": 20,
}


class EngineeringTests(unittest.TestCase):
    def test_specification_and_unreachable(self):
        for key, bad in (
            ("name", "../outside"),
            ("link1_mm", math.nan),
            ("cube_mm", 22),
            ("link2_mm", 111),
            ("payload_g", True),
            ("payload_g", 21),
        ):
            with self.subTest(key=key, value=bad), self.assertRaises(ValueError):
                m.Design.parse({**SPEC, key: bad})
        d = m.Design.parse(SPEC)
        for xy in ((450, 0), (0, 0), (220, 0), (-215, -1)):
            with self.assertRaises(ValueError):
                d.inverse(*xy)
        self.assertLess(d.clearance(2.75), 0)

    def test_target_reach_over_supported_variants(self):
        for a, b in ((110, 110), (130, 90), (110, 90), (130, 110)):
            d = m.Design(a, b, 20)
            for x, y in m.TARGETS.values():
                p, q = d.inverse(x, y)
                self.assertAlmostEqual(x, a * math.cos(p) + b * math.cos(p + q))
                self.assertAlmostEqual(y, a * math.sin(p) + b * math.sin(p + q))
                self.assertGreater(d.clearance(q), 2)
            result = m.loads(d, {"upper": 81, "forearm": 70, "finger": 2.7})
            self.assertLess(result["tip_proxy_mm"], 1)

    def test_load_screen_detects_overweight_components(self):
        with self.assertRaisesRegex(ValueError, "concept screen failed"):
            m.loads(m.Design.parse(SPEC), {"upper": 81, "forearm": 70, "finger": 600})

    def test_no_overwrite_or_unknown_tool(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "marker").write_text("immutable")
            with self.assertRaises(ValueError):
                m.build(SPEC, root)
            self.assertEqual("immutable", (root / "marker").read_text())
            with self.assertRaises(ValueError):
                check("shell", root, root / "other")
            with (
                patch("rb.cad_tools.shutil.which", return_value=None),
                self.assertRaises(FileNotFoundError),
            ):
                check("freecad", root, root / "other")
            self.assertFalse((root / "other").exists())


class GeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.dir = Path(cls.tmp.name)
        cls.out = cls.dir / "mechanical"
        cls.report = m.build(SPEC, cls.out)

    def test_shell_count_and_units(self):
        r = self.report
        self.assertEqual(11, r["assembly_solids"])
        self.assertEqual(6, sum(k["units"] for k in r["parts"].values()))
        self.assertFalse(r["fabrication_authorized"])
        self.assertAlmostEqual(_dims((self.out / "assembly.stl").read_bytes())[2], 157)
        self.assertEqual(r, json.loads((self.out / "assessment.json").read_bytes()))
        self.assertEqual(r["exact_interference_poses"], ["pick", "place"])
        self.assertGreater(r["loads"]["fit_print_proxy_at_1800_MPa_mm"], 2)
        self.assertGreater(r["loads"]["floor_margin_after_proxy_mm"], 1)
        self.assertEqual(
            "420mm", ET.parse(self.out / "drawing.svg").getroot().get("width")
        )

    def test_expected_bore_volumes(self):
        for name, p in (("upper", 120), ("forearm", 100)):
            target = (p * 40 + math.pi * (20**2 - 8 * 1.8**2)) * 10
            self.assertAlmostEqual(
                target, self.report["parts"][name]["volume_mm3"], places=3
            )
        target = (16 * 6 - 2 * math.pi * (1.2**2)) * 24
        self.assertAlmostEqual(
            target, self.report["parts"]["finger"]["volume_mm3"], places=3
        )

    def test_collision_with_coincident_solids(self):
        import cadquery as cq

        shape = cq.Workplane("XY").box(3, 4, 5).val()
        m._clashes({"a": shape, "b": shape.translate((0, 0, 5))})
        with self.assertRaisesRegex(ValueError, "interference"):
            m._clashes({"a": shape, "b": shape.translate((0, 0, 4.99))})

    def test_truncated_or_rescaled_stl(self):
        stl = self.out / "parts" / "foot.stl"
        wrong = self.dir / "truncated.stl"
        wrong.write_bytes(stl.read_bytes()[:-50])
        with self.assertRaisesRegex(ValueError, "Invalid binary"):
            m.mesh_check(wrong, [80, 80, 8], 50086)
        with self.assertRaisesRegex(ValueError, "dimensions"):
            m.mesh_check(stl, [80, 80, 8.1], 50086)

    def test_changed_scad_is_never_executed(self):
        other = self.dir / "review"
        other.mkdir()
        (other / "assessment.json").write_bytes(
            (self.out / "assessment.json").read_bytes()
        )
        (other / "PicoSCARA.scad").write_text("IMPORTED_FOREIGN_CODE")

        def failed_tool(cmd, cwd):
            source = (cwd / "mechanism.scad").read_text()
            self.assertNotIn("IMPORTED_FOREIGN_CODE", source)
            self.assertIn("L1 = 120.0", source)
            raise RuntimeError("simulated external tool failure")

        with (
            patch("rb.cad_tools._tool", return_value="/test/openscad"),
            patch("rb.cad_tools._invoke", side_effect=failed_tool),
            self.assertRaisesRegex(RuntimeError, "simulated"),
        ):
            check("openscad", other, self.dir / "failed")
        self.assertFalse((self.dir / "failed").exists())

    def test_receipts_and_remaining_counts(self):
        entry = reconcile(self.out)
        ledger = self.dir / "tracking.json"
        blob = b"fixture receiving inspection 005"
        doc = self.dir / "A55.evidence"
        doc.write_bytes(blob)
        record = {
            "item": "DRV",
            "id": "A55",
            "lot": "L52",
            "quantity": 2,
            "evidence_sha256": sha(blob),
            "measurements": {"nominal_V": 12, "axis_limit_A": 1.0},
        }
        entry["receipts"] = [record]
        ledger.write_text(json.dumps(entry))
        result = reconcile(self.out, ledger)
        self.assertEqual(2, result["missing"]["DRV"])
        self.assertEqual("INCOMPLETE", result["status"])
        self.assertFalse(result["physical_approval"])
        for update in (
            {"item": "BAD"},
            {"id": "../../escape"},
            {"quantity": 5},
            {"quantity": True},
            {"measurements": {"nominal_V": 24, "axis_limit_A": 1.0}},
            {"evidence_sha256": "fake"},
        ):
            entry["receipts"] = [{**record, **update}]
            ledger.write_text(json.dumps(entry))
            with self.assertRaises(ValueError):
                reconcile(self.out, ledger)
        entry["receipts"] = [record, record]
        ledger.write_text(json.dumps(entry))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            reconcile(self.out, ledger)
        entry.update(receipts=[record], bom_sha256="different")
        ledger.write_text(json.dumps(entry))
        with self.assertRaisesRegex(ValueError, "revision"):
            reconcile(self.out, ledger)
