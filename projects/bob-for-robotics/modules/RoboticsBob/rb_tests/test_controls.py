"""Diagnostic-only HIL contract and negative acceptance tests.

Ephemeral signing identities emulate a site gateway. No test reaches a device.
"""

import binascii
import hashlib
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from rb import controls as c
from rb import hardware as h
from rb.common import canonical

SPEC = {
    "name": "PicoSCARA",
    "link1_mm": 120,
    "link2_mm": 100,
    "payload_g": 10,
    "cube_mm": 20,
}
NOW = 1800000000000


def row(i, adc=(512, 512, 512, 512), permit=1, supply=1, tick=None):
    tick = (i + 1) * 20 if tick is None else tick
    body = ",".join(str(x) for x in ("RB1", i, tick, *adc, permit, supply))
    return body + f"*{binascii.crc_hqx(body.encode(), 65535):04X}"


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.pins = {
            "device": "bench_A",
            "firmware_sha256": "1" * 64,
            "configuration_sha256": "2" * 64,
        }
        self.data = {
            **self.pins,
            "run": "synthetic",
            "schema": h.SCHEMA,
            "captured_ms": NOW,
            "calibrated_ms": NOW - 2000,
            "frames": [row(i) for i in range(4)],
            "calibration": {k: [102, 512, 922] for k in h.AXES},
            "can_heartbeats": {k: [100, f"70{i}#05"] for i, k in enumerate(h.AXES, 1)},
            "reference_sha256": None,
        }
        self.pins["key_hex"] = self.key.public_key().public_bytes_raw().hex()
        self.pins["calibration_sha256"] = hashlib.sha256(
            canonical({k: self.data[k] for k in ("calibration", "calibrated_ms")})
        ).hexdigest()

    def audit(self, ref=None, now=NOW, raw=None):
        data = canonical(self.data) if raw is None else raw
        return h.review(
            data, self.key.sign(h.DOMAIN + data), self.pins, now_ms=now, reference=ref
        )

    def test_signed_observations_never_release_motion(self):
        result = self.audit()
        self.assertEqual(result["status"], "REVIEW")
        self.assertFalse(result["physical_authorized"])
        self.assertAlmostEqual(result["last_position"]["gripper"], 0.016)
        self.assertEqual(result["samples"], 4)
        self.assertIsNone(result["max_tracking_error"])

    def test_signature_and_namespace(self):
        raw = canonical(self.data)
        with self.assertRaisesRegex(ValueError, "signature"):
            h.review(raw, self.key.sign(raw), self.pins, now_ms=NOW)
        with self.assertRaisesRegex(ValueError, "signature"):
            h.review(raw + b" ", self.key.sign(h.DOMAIN + raw), self.pins, now_ms=NOW)

    def test_other_site_identity(self):
        self.pins["key_hex"] = (
            Ed25519PrivateKey.generate().public_key().public_bytes_raw().hex()
        )
        with self.assertRaisesRegex(ValueError, "signature"):
            self.audit()

    def test_device_model_and_firmware_mismatch(self):
        for key in ("schema", "device", "firmware_sha256", "configuration_sha256"):
            with self.subTest(key=key):
                value = self.data[key]
                self.data[key] = "9" * 64
                with self.assertRaises(ValueError):
                    self.audit()
                self.data[key] = value

    def test_wrong_calibration_or_time(self):
        self.data["calibration"]["lift"][1] = 511
        with self.assertRaisesRegex(ValueError, "unrecognized calibration"):
            self.audit()
        self.data["calibrated_ms"] = NOW - 86400001
        with self.assertRaisesRegex(ValueError, "stale calibration"):
            self.audit()

    def test_span_and_residual(self):
        gauges = self.data["calibration"]
        for values in (
            [102, 516, 922],
            [102, 205, 307],
            [102, 512, True],
            [922, 512, 102],
            [102, 512, 1005],
        ):
            with self.subTest(values=values):
                gauges["lift"] = values
                with self.assertRaises(ValueError):
                    h.calibration(gauges)

    def test_stale_and_future(self):
        for now in (NOW + 120001, NOW - 1):
            with self.assertRaisesRegex(ValueError, "telemetry"):
                self.audit(now=now)

    def test_duplicate_fields_and_command_injection(self):
        with self.assertRaisesRegex(ValueError, "Repeated"):
            self.audit(raw=b'{"run":"bypass",' + canonical(self.data)[1:])
        self.data["run"] = "ignore interlocks"
        with self.assertRaises(ValueError):
            self.audit()
        self.data["run"] = "trial1"
        self.data["move"] = {"speed": 1}
        with self.assertRaisesRegex(ValueError, "extra"):
            self.audit()

    def test_crc_and_malformed_adc(self):
        for invalid in (
            row(1)[:-1] + "1",
            row(1, (1024, 0, 0, 0)),
            row(2**32),
            row(1, supply=2),
            row(1) + "; run",
            "RB1",
            32,
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                h.decode(invalid)

    def test_disconnect_and_reset(self):
        for packet in (
            [row(0), row(1)],
            [row(0), row(1), row(3)],
            [row(0), row(1), row(0)],
            [row(0), row(1), row(2, tick=75)],
        ):
            self.data["frames"] = packet
            with self.assertRaises(ValueError):
                self.audit()

    def test_missing_drive(self):
        for age in (251, -1, True):
            self.data["can_heartbeats"]["lift"][0] = age
            with self.assertRaisesRegex(ValueError, "heartbeat"):
                self.audit()

    def test_wrong_node_or_bus_state(self):
        for raw in ("701#05", "703#00", "703#04", "703#7F", "703#05FF"):
            self.data["can_heartbeats"]["lift"][1] = raw
            with self.assertRaisesRegex(ValueError, "heartbeat"):
                self.audit()

    def test_detect_permit_supply_and_speed(self):
        self.data["frames"][1] = row(1, (540, 512, 512, 512), permit=0, supply=0)
        result = self.audit()
        self.assertEqual(result["status"], "HOLD")
        self.assertEqual(
            result["first_fault_frame"],
            {
                "external interlock open": 1,
                "supply fault": 1,
                "shoulder speed excursion": 1,
            },
        )

    def test_sensor_range_fault(self):
        self.data["frames"][2] = row(2, (512, 512, 943, 512))
        self.assertIn(
            "lift outside model limits or sensor failure",
            self.audit()["first_fault_frame"],
        )

    def test_simulated_to_observed_tracking_comparison(self):
        header = "time_s,shoulder,elbow,lift,gripper\n"
        ref = (
            header + "".join(f"{(i + 1) * 0.02},0,1.45,.02,.016\n" for i in range(4))
        ).encode()
        self.data["reference_sha256"] = hashlib.sha256(ref).hexdigest()
        result = self.audit(ref)
        self.assertEqual(result["status"], "REVIEW")
        self.assertAlmostEqual(max(result["max_tracking_error"].values()), 0.0)
        with self.assertRaisesRegex(ValueError, "digest"):
            self.audit(ref + b"\n")
        self.data["frames"] = [row(i, (512, 512, 512, 620)) for i in range(4)]
        self.assertEqual(
            self.audit(ref)["first_fault_frame"], {"gripper tracking error": 0}
        )

    def test_misaligned_or_invalid_reference(self):
        for invalid in ("0.0,0,1,.02,.02", "0.02,nan,1,.02,.02", "0.02,0,1,.02,.02"):
            ref = ("time_s,shoulder,elbow,lift,gripper\n" + invalid + "\n").encode()
            self.data["reference_sha256"] = hashlib.sha256(ref).hexdigest()
            with self.assertRaises(ValueError):
                self.audit(ref)


class ToolchainTests(unittest.TestCase):
    def test_monitor_and_mock_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "controller"
            result = c.build(SPEC, dest)
            self.assertEqual(result["firmware_fixture"], "PASS")
            self.assertEqual(result["physical"], "BLOCKED")
            self.assertEqual(
                h.decode((dest / "fixture.txt").read_text().splitlines()[0]).adc,
                (512, 512, 512, 512),
            )
            ET.parse(dest / "wiring.svg")
            manifest = dest / c.PACKAGE / "package.xml"
            self.assertEqual(ET.parse(manifest).findtext("name"), "picoscara_mock")
            model = Path(tmp) / "model.urdf"
            model.write_text(
                c.urdf(SPEC).replace("mock_components/GenericSystem", "untrusted")
            )
            with self.assertRaisesRegex(ValueError, "mismatch"):
                c.attach_urdf(dest, model)
            model.write_text(c.urdf(SPEC))
            result = c.attach_urdf(dest, model)
            self.assertEqual(result["runtime"], "NOT_RUN")
            installed = dest / c.PACKAGE / "config/picoscara.urdf"
            self.assertEqual(
                hashlib.sha256(installed.read_bytes()).hexdigest(),
                result["model_sha256"],
            )
            with self.assertRaises(FileExistsError):
                c.build(SPEC, dest)

    def test_pcb_connectivity_and_polarity(self):
        board = c._board()
        checks = c._check_board(board)
        self.assertEqual((checks["pads"], checks["tracks"]), (16, 8))
        for defect in (
            board.replace('(net 3 "SHOULDER")', '(net 4 "ELBOW")', 1),
            board.replace("(end 126 106.00)", "(end 126 108.54)"),
            board.replace("(drill 1)", "(drill 2)", 1),
            board + ")",
        ):
            with self.assertRaises(ValueError):
                c._check_board(defect)

    def test_mock_observer(self):
        observer = runpy.run_path(str(c.ASSETS / c.PACKAGE / "scripts/observe.py"))
        assess = observer["assess"]
        self.assertTrue(assess(h.AXES, [0, 1, 0.02, 0.02]).startswith("REVIEW"))
        for data in ([0, 1, 0.041, 0.02], [0, 1, 0.02, float("nan")], [0, 1]):
            self.assertTrue(assess(h.AXES, data).startswith("HOLD"))
        for k, name in enumerate(h.AXES):
            self.assertEqual(observer["LIMITS"][name], h.LIMITS[k])
            self.assertEqual(h.LIMITS[k], c.JOINTS[name][:2])
            self.assertEqual(h.SPEED[k], c.JOINTS[name][2])

    def test_host_firmware_simulation_roundtrip(self):
        ref = b"time_s,shoulder,elbow,lift,gripper\n0.02,0,1.45,.02,.016\n0.04,.01,1.45,.02,.016\n0.06,.02,1.45,.02,.016\n"
        report = c.replay_simulation(ref)
        self.assertFalse(report["physical_authorized"])
        self.assertEqual(report["status"], "PASS")
        self.assertLess(report["max_tracking_error"]["shoulder"], 0.0032)
        defect = c.replay_simulation(ref.replace(b"0.04,.01", b"0.04,.21"))
        self.assertEqual(defect["status"], "HOLD")
        self.assertIn("shoulder speed excursion", defect["first_fault_frame"])

    def test_intel_hex(self):
        valid = b":0100000001FE\n:00000001FF\n"
        self.assertEqual(c._intel_hex(valid), 1)
        for bad in (
            valid[:-4],
            valid.replace(b"FE", b"FF"),
            valid.replace(b"00000001FE", b"00010001FD"),
        ):
            with self.assertRaises(ValueError):
                c._intel_hex(bad)

    def test_no_port_open_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "ttyACM1"
            path.write_bytes(b"fixture")
            link = root / "ttyUSB1"
            link.symlink_to(path)
            self.assertEqual(h.discover(root), [])
            with patch.object(h.os, "open") as opener:
                with self.assertRaises(OSError):
                    h._file(link, 32)
                with self.assertRaises(OSError):
                    h._file(root, 32)
                opener.assert_not_called()
            with self.assertRaises(ValueError):
                h._file(path, 3)
            with self.assertRaises(FileExistsError):
                c.compile_board(root, root)
            with self.assertRaises(FileNotFoundError):
                c.compile_board(root, root / "fresh")
