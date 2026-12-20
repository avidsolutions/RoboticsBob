"""Read only. Audit an external gateway's signed capture without opening a robot port.

Signatures bind the exact UTF-8 packet to a site-controlled public key. A valid
observation never issues a release, renews a calibration or authorizes motion.
"""

from __future__ import annotations

import argparse
import binascii
import csv
import hashlib
import io
import json
import os
import re
import stat
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from partner import parse

AXES = ("shoulder", "elbow", "lift", "gripper")
LIMITS = ((-2.60, 2.60), (0.15, 2.75), (0.0, 0.040), (0.0, 0.032))
SPEED = (1.0, 1.0, 0.06, 0.06)
MAX_TRACKING_ERROR = (0.05, 0.05, 0.0015, 0.0015)
SCHEMA = "picoscara.capture/1"
DOMAIN = b"roboticsbob/picoscara/telemetry/v1\x00"
MAX_FRAMES = 3000
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
_HEX = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Frame:
    sequence: int
    tick_ms: int
    adc: tuple[int, ...]
    permit_mirror: bool
    supply_mirror: bool


def require(test: bool, reason: str) -> None:
    if not test:
        raise ValueError(reason)


def _file(path: Path, limit: int) -> bytes:
    """Refuse special files, symlinks and oversized captures."""
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise OSError("expected a regular file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        current = os.fstat(fd)
        require(
            stat.S_ISREG(current.st_mode) and os.path.samestat(before, current),
            "file changed during read",
        )
        data = stream.read(limit + 1)
    require(0 < len(data) <= limit, "invalid file size")
    return data


def discover(root: Path = Path("/dev")) -> list[str]:
    """Only enumerate likely USB serial character-device names. Never open one."""
    return sorted(
        str(p)
        for pattern in ("cu.usbmodem*", "cu.usbserial*", "ttyACM*", "ttyUSB*")
        for p in root.glob(pattern)
        if stat.S_ISCHR(p.lstat().st_mode)
    )


def decode(row: str) -> Frame:
    require(
        type(row) is str
        and len(row) <= 80
        and bool(
            re.fullmatch(
                r"RB1,[0-9]{1,10},[0-9]{1,10}(?:,[0-9]{1,4}){4},[01],[01]\*[0-9A-F]{4}",
                row,
            )
        ),
        "unexpected monitor record",
    )
    body, crc = row.split("*")
    require(
        binascii.crc_hqx(body.encode("ascii"), 65535) == int(crc, 16),
        "monitor checksum mismatch",
    )
    seq, tick, *channels, permit, supply = map(int, body.split(",")[1:])
    require(max(seq, tick) < 2**32 and max(channels) <= 1023, "counter or ADC overflow")
    return Frame(seq, tick, tuple(channels), bool(permit), bool(supply))


def _object(data: Any, fields: tuple[str, ...]) -> None:
    require(
        type(data) is dict and set(data) == set(fields),
        "invalid or extra packet fields",
    )


def _string(value: Any, pattern: re.Pattern) -> None:
    require(
        type(value) is str and pattern.fullmatch(value) is not None,
        "invalid identifier",
    )


def calibration(data: dict) -> list[tuple[float, float]]:
    """Fit a position map from independent gauge readings and verify a held-out midpoint."""
    _object(data, AXES)
    result = []
    for name, (lo, hi) in zip(AXES, LIMITS):
        samples = data[name]
        require(
            type(samples) is list
            and len(samples) == 3
            and all(type(v) is int and 50 <= v <= 973 for v in samples),
            f"{name} invalid calibration readings",
        )
        low, middle, high = samples
        require(
            high - low >= 700 and abs(middle - (low + high) / 2) <= 2,
            f"{name} span or nonlinearity",
        )
        scale = (hi - lo) / (high - low)
        result.append((scale, low))
    return result


def _reference(raw: bytes) -> list[tuple[float, ...]]:
    """Time-aligned 50 Hz simulation samples, explicitly bound to signed capture."""
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    names = rows.fieldnames or []
    require(
        len(names) == len(set(names)) and {"time_s", *AXES}.issubset(names),
        "bad simulation header",
    )
    result = []
    for i, row in enumerate(rows, start=1):
        require(
            i <= MAX_FRAMES and None not in row and None not in row.values(),
            "invalid reference rows",
        )
        try:
            values = tuple(float(row[k]) for k in AXES)
            seconds = float(row["time_s"])
        except ValueError:
            raise ValueError("invalid reference numbers") from None
        require(
            abs(seconds - i / 50.0) < 0.00001
            and all(lo <= v <= hi for v, (lo, hi) in zip(values, LIMITS)),
            "invalid reference time or position",
        )
        result.append(values)
    return result


def _diagnose(frames: list[str], gauges: dict, reference: bytes | None = None) -> dict:
    fit = calibration(gauges)
    require(
        type(frames) is list and 3 <= len(frames) <= MAX_FRAMES,
        "empty or short capture",
    )
    ref = _reference(reference) if reference is not None else None
    if ref is not None:
        require(len(ref) == len(frames), "simulation and hardware length mismatch")
    faults = {}
    peak_error = [0.0] * 4
    peak_speed = [0.0] * 4
    last_frame = None
    previous = None
    for i, row in enumerate(frames):
        frame = decode(row)
        if not frame.permit_mirror:
            faults.setdefault("external interlock open", i)
        if not frame.supply_mirror:
            faults.setdefault("supply fault", i)
        if i == 0:
            first = frame.tick_ms
        dt = 0
        if last_frame is not None:
            dt = (frame.tick_ms - last_frame.tick_ms) / 1000.0
            require(
                frame.sequence == last_frame.sequence + 1 and 0.018 <= dt <= 0.025,
                "monitor disconnected, lost frame or counter reset",
            )
        if ref is not None:
            require(abs(frame.tick_ms - first - i * 20) <= 5, "clock misalignment")
        current = []
        for j, (name, (scale, zero), (lo, hi)) in enumerate(zip(AXES, fit, LIMITS)):
            value = (frame.adc[j] - zero) * scale + lo
            current.append(value)
            if not lo - 1e-12 <= value <= hi + 1e-12:
                faults.setdefault(f"{name} outside model limits or sensor failure", i)
            if previous is not None:
                change = abs(value - previous[j])
                peak_speed[j] = max(peak_speed[j], change / dt)
                # Quantized differences can err by one count between two samples.
                if change > SPEED[j] * dt + scale + 1e-12:
                    faults.setdefault(f"{name} speed excursion", i)
            if ref is not None:
                error = abs(value - ref[i][j])
                peak_error[j] = max(peak_error[j], error)
                if error > MAX_TRACKING_ERROR[j]:
                    faults.setdefault(f"{name} tracking error", i)
        last_frame, previous = frame, current
    return {
        "samples": len(frames),
        "elapsed_ms": last_frame.tick_ms - first,
        "first_fault_frame": faults,
        "max_speed": dict(zip(AXES, peak_speed)),
        "max_tracking_error": dict(zip(AXES, peak_error)) if ref is not None else None,
        "last_position": dict(zip(AXES, previous)),
    }


def review(
    raw: bytes,
    signature: bytes,
    trusted: dict,
    *,
    now_ms: int,
    reference: bytes | None = None,
) -> dict:
    """Authenticate first. The caller obtains trusted pins separately from the packet.

    Signed observations can be reviewed again within the observation window.
    They never constitute a one-time authorization or operate a machine.
    """
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    _object(
        trusted,
        (
            "device",
            "key_hex",
            "firmware_sha256",
            "configuration_sha256",
            "calibration_sha256",
        ),
    )
    _string(trusted["device"], _ID)
    for k, v in trusted.items():
        if k != "device":
            _string(v, _HEX)
    require(0 < len(raw) <= 512 * 1024 and len(signature) == 64, "invalid capture size")
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(trusted["key_hex"])).verify(
            signature, DOMAIN + raw
        )
    except InvalidSignature as exc:
        raise ValueError("gateway signature rejected") from exc
    packet = parse(raw)
    _object(
        packet,
        (
            "schema",
            "run",
            "device",
            "firmware_sha256",
            "configuration_sha256",
            "captured_ms",
            "calibrated_ms",
            "calibration",
            "frames",
            "can_heartbeats",
            "reference_sha256",
        ),
    )
    _string(packet["run"], _ID)
    require(packet["schema"] == SCHEMA, "unsupported protocol version")
    for k in ("device", "firmware_sha256", "configuration_sha256"):
        require(packet[k] == trusted[k], f"unexpected {k}")
    stamp, calibrated = packet["captured_ms"], packet["calibrated_ms"]
    require(
        type(stamp) is int and 0 <= now_ms - stamp <= 120000,
        "stale or future telemetry",
    )
    require(
        type(calibrated) is int and 0 <= stamp - calibrated <= 86400000,
        "stale calibration",
    )
    calibration_bytes = json.dumps(
        {"calibrated_ms": calibrated, "calibration": packet["calibration"]},
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    require(
        hashlib.sha256(calibration_bytes).hexdigest() == trusted["calibration_sha256"],
        "unrecognized calibration",
    )
    heartbeats = packet["can_heartbeats"]
    _object(heartbeats, AXES)
    for node_id, axis in enumerate(AXES, start=1):
        pair = heartbeats[axis]
        require(
            type(pair) is list
            and len(pair) == 2
            and type(pair[0]) is int
            and 0 <= pair[0] <= 250,
            "stale or missing drive heartbeat",
        )
        # Restrict to the latest recorded one-byte NMT heartbeat of the assigned node.
        # A network state is not a statement about torque, position or protective readiness.
        require(
            pair[1] == f"{0x700 + node_id:03X}#05",
            f"{axis} CANopen heartbeat or state mismatch",
        )
    require(
        packet["reference_sha256"]
        == (hashlib.sha256(reference).hexdigest() if reference is not None else None),
        "reference digest mismatch",
    )
    findings = _diagnose(packet["frames"], packet["calibration"], reference)
    require(
        stamp - calibrated >= findings["elapsed_ms"], "calibration after session start"
    )
    return {
        "status": "HOLD" if findings["first_fault_frame"] else "REVIEW",
        "scope": "signed gateway observation only",
        "physical_authorized": False,
        "run": packet["run"],
        "device": packet["device"],
        "captured_ms": stamp,
        "sha256": hashlib.sha256(raw).hexdigest(),
        **findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    sub.add_parser("discover", help="list USB serial device names without opening them")
    check = sub.add_parser("review", help="verify a site gateway capture offline")
    check.add_argument("--trust", type=Path, required=True)
    check.add_argument("--capture", type=Path, required=True)
    check.add_argument("--signature", type=Path, required=True)
    check.add_argument("--reference", type=Path)
    args = parser.parse_args()
    try:
        if args.operation == "discover":
            result = {"ports": discover(), "opened": 0, "physical_authorized": False}
        else:
            result = review(
                _file(args.capture, 512 * 1024),
                _file(args.signature, 64),
                parse(_file(args.trust, 4096)),
                now_ms=time.time_ns() // 1000000,
                reference=_file(args.reference, 3_000_000) if args.reference else None,
            )
    except (
        ValueError,
        OSError,
        RecursionError,
        ImportError,
        csv.Error,
        OverflowError,
    ) as exc:
        print(
            json.dumps(
                {
                    "status": "HOLD",
                    "physical_authorized": False,
                    "reason": str(exc)
                    if type(exc) is ValueError
                    else type(exc).__name__,
                }
            )
        )
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 2 if result.get("status") == "HOLD" else 0


if __name__ == "__main__":
    raise SystemExit(main())
