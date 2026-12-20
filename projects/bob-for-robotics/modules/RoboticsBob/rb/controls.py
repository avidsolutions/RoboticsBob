"""PicoSCARA electrical design, firmware compiler and isolated mock ROS workspace.

Only the developer CLI accepts the path of a trusted, preinstalled Arduino toolchain.
User objectives, project data, gateway packets and model output cannot select tools.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import hardware
from .sim_model import AXES, JOINTS, dimensions, urdf

ASSETS = Path(__file__).with_name("controls_assets")
PACKAGE = Path("ros_ws/src/picoscara_mock")


def _json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def _run(args: list, cwd: Path, timeout: int = 60) -> str:
    # Limit environmental compiler overrides and keep credentials out of child tools.
    env = {k: os.environ[k] for k in ("HOME", "TMPDIR", "LANG") if k in os.environ}
    env.update(PATH="/usr/bin:/bin", LC_ALL="C")
    result = subprocess.run(
        args,
        stdin=subprocess.DEVNULL,
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(f"{Path(args[0]).name} failed with code {result.returncode}")
    return result.stdout


def _intel_hex(data: bytes) -> int:
    """Check an Uno flash image for checksums, bounds, gaps and end marker."""
    if not 0 < len(data) < 131072:
        raise ValueError("invalid image size")
    rows = data.decode("ascii").splitlines()
    if len(rows) < 2 or rows[-1] != ":00000001FF":
        raise ValueError("missing image terminator")
    total = 0
    for row in rows[:-1]:
        if not re.fullmatch(r":[0-9A-F]{12,520}", row):
            raise ValueError("malformed HEX line")
        chunk = bytes.fromhex(row[1:])
        if (
            sum(chunk) % 256
            or not chunk[0]
            or chunk[0] != len(chunk) - 5
            or chunk[3]
            or int.from_bytes(chunk[1:3], "big") != total
        ):
            raise ValueError("invalid checksum, type or offset")
        total += chunk[0]
    if not 0 < total <= 32256:
        raise ValueError("Uno image does not fit")
    return total


def compile_board(toolchain: Path, out: Path) -> dict:
    """Compile the bundled diagnostic monitor only. No upload, ports or board discovery."""
    if out.exists() or out.is_symlink():
        raise FileExistsError("use a fresh output directory")
    root = toolchain.resolve(strict=True)
    exe = (root / "arduino-cli").resolve(strict=True)
    cfg = (root / "arduino-cli.yaml").resolve(strict=True)
    if exe.parent != root or cfg.parent != root:
        raise ValueError("toolchain files must reside in the trusted directory")
    cmd = [exe, "--config-file", cfg]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        cli = json.loads(_run(cmd + ["version", "--format", "json"], folder))
        cores = json.loads(_run(cmd + ["core", "list", "--format", "json"], folder))
        platforms = {e["id"]: e.get("installed_version") for e in cores["platforms"]}
        if cli["VersionString"] != "1.4.1" or platforms.get("arduino:avr") != "1.8.6":
            raise ValueError("expected Arduino CLI 1.4.1 and arduino:avr 1.8.6")
        project = folder / "monitor"
        project.mkdir()
        source = (ASSETS / "monitor/monitor.ino").read_bytes()
        (project / "monitor.ino").write_bytes(source)
        _run(
            cmd
            + [
                "compile",
                "--fqbn",
                "arduino:avr:uno",
                "--output-dir",
                folder / "image",
                project,
            ],
            folder,
            180,
        )
        image = (folder / "image/monitor.ino.hex").read_bytes()
    result = {
        "status": "PASS",
        "scope": "compile only",
        "uploaded": False,
        "board": "arduino:avr:uno",
        "core": "1.8.6",
        "arduino_cli": cli["VersionString"],
        "firmware_sha256": hashlib.sha256(image).hexdigest(),
        "flash_bytes": _intel_hex(image),
        "source_sha256": hashlib.sha256(source).hexdigest(),
    }
    out.mkdir(parents=True)
    (out / "monitor.ino.hex").write_bytes(image)
    _json(out / "build.json", result)
    return result


def _firmware_simulator(adc: str | None = None) -> tuple[list[str], str]:
    """Run the same Arduino sketch against an input-only C++ HAL and inject two faults."""
    compiler = next(
        (p for p in ("/usr/bin/clang++", "/usr/bin/g++") if Path(p).is_file()), None
    )
    if not compiler:
        raise FileNotFoundError("install the system C++ compiler")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        binary = folder / "monitor"
        _run(
            [
                compiler,
                "-std=c++17",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-I",
                ASSETS / "host",
                ASSETS / "host/regression.cpp",
                "-o",
                binary,
            ],
            folder,
        )
        if adc is not None:
            (folder / "simulated-adc.txt").write_text(adc, encoding="ascii")
        rows = _run(
            [binary, "replay"] if adc is not None else [binary], folder, 10
        ).splitlines()
    return rows, Path(compiler).name


def host_regression() -> tuple[list[str], dict]:
    rows, compiler = _firmware_simulator()
    gauges = {axis: [102, 512, 922] for axis in AXES}
    report = hardware._diagnose(rows, gauges)
    expected = {"external interlock open": 4, "supply fault": 5}
    if report["first_fault_frame"] != expected or len(rows) != 6:
        raise RuntimeError("monitor fixture failed to detect the two injected faults")
    return rows, {
        "scope": "synthetic C++ input fixture",
        "compiler": Path(compiler).name,
        "expected": expected,
        "actual": report,
        "status": "PASS",
    }


# Monitor-only pass-through. J1 feeds the Uno, J2 terminates the transducer harness.
HARNESS = (
    ("VREF5", "5V", "Transducer excitation only"),
    ("GND5", "GND", "Isolated monitor return"),
    ("SHOULDER", "A0", "Shoulder wiper"),
    ("ELBOW", "A1", "Elbow wiper"),
    ("LIFT", "A2", "Lift wiper"),
    ("GRIP", "A3", "Jaw aperture wiper"),
    ("PERMIT_N", "D2", "Isolated interlock mirror"),
    ("SUPPLY_N", "D3", "Isolated supply mirror"),
)


def _board() -> str:
    """A passive 30 × 30 mm connector coupon. No drive or safety paths."""
    parts = [
        "(kicad_pcb (version 20221018) (generator roboticsbob)",
        '(general (thickness 1.6)) (paper "A4")',
        '(layers (0 "F.Cu" signal) (31 "B.Cu" signal) (36 "B.SilkS" user "b.silkscreen")',
        '(37 "F.SilkS" user "f.silkscreen") (38 "B.Mask" user) (39 "F.Mask" user)',
        '(44 "Edge.Cuts" user)) (setup (pad_to_mask_clearance 0)) (net 0 "")',
    ]
    for index, (net, _, _) in enumerate(HARNESS, 1):
        parts.append(f'(net {index} "{net}")')
    for ref, x in (("J1", 104), ("J2", 126)):
        parts.extend(
            [
                '(footprint "RB_Header_1x08" (layer "F.Cu")',
                f"(at {x} 106) (attr through_hole)",
                (
                    f'(fp_text reference "{ref}" (at 0 -3) (layer "F.SilkS") '
                    "(effects (font (size 1 1) (thickness 0.15))))"
                ),
                (
                    '(fp_text value "1x08" (at 0 21) (layer "F.SilkS") '
                    "(effects (font (size 1 1) (thickness 0.15))))"
                ),
            ]
        )
        for index, (net, _, _) in enumerate(HARNESS, 1):
            shape = "rect" if index == 1 else "circle"
            parts.append(
                f'(pad "{index}" thru_hole {shape} (at 0 {(index - 1) * 2.54:.2f}) '
                f'(size 1.8 1.8) (drill 1) (layers "*.Cu" "*.Mask") (net {index} "{net}"))'
            )
        parts.append(")")
    parts.append(
        '(gr_rect (start 100 100) (end 130 130) (layer "Edge.Cuts") (width 0.05) (fill none))'
    )
    for index, (net, _, _) in enumerate(HARNESS, 1):
        y = 106 + (index - 1) * 2.54
        parts.extend(
            [
                (
                    f"(segment (start 104 {y:.2f}) (end 126 {y:.2f}) (width 0.4) "
                    f'(layer "F.Cu") (net {index}))'
                ),
                (
                    f'(gr_text "{net}" (at 115 {y:.2f}) (layer "F.SilkS") '
                    "(effects (font (size 1 1) (thickness 0.15))))"
                ),
            ]
        )
    return "\n".join(parts + [")", ""])


def _check_board(board: str) -> dict:
    """Read back this generator's restricted straight-through topology in millimetres.

    Independent of the generator, check traces against the intended harness pin map.
    A broader board format or a revised layout requires a proper KiCad review.
    """
    import shlex

    tokens = shlex.shlex(board, posix=True, punctuation_chars="()")
    tokens.whitespace_split = True
    stack = [[]]
    for token in tokens:
        if token.startswith(("(", ")")):
            for bracket in token:
                if bracket == "(":
                    stack.append([])
                elif bracket == ")" and len(stack) > 1:
                    closed = stack.pop()
                    stack[-1].append(closed)
                else:
                    raise ValueError("unbalanced board expression")
        else:
            stack[-1].append(token)
    if len(stack) != 1 or len(stack[0]) != 1 or stack[0][0][0] != "kicad_pcb":
        raise ValueError("malformed PCB")
    root = stack[0][0]

    def fields(record, key):
        return [v[1:] for v in record if isinstance(v, list) and v[0] == key]

    def single(record, key):
        values = fields(record, key)
        if len(values) != 1:
            raise ValueError("missing or duplicate PCB field")
        return values[0]

    nets = [[str(i), row[0]] for i, row in enumerate(HARNESS, 1)]
    if (
        fields(root, "net") != [["0", ""]] + nets
        or fields(root, "zone")
        or fields(root, "via")
    ):
        raise ValueError("unexpected copper or nets")
    footprints = fields(root, "footprint")
    segments = fields(root, "segment")
    if len(footprints) != 2 or len(segments) != len(nets):
        raise ValueError("incomplete connector coupon")
    anchors = []
    for ref, x, fp in zip(("J1", "J2"), (104.0, 126.0), footprints):
        if fields(fp, "fp_text")[0][:2] != ["reference", ref] or single(fp, "at") != [
            str(int(x)),
            "106",
        ]:
            raise ValueError("misplaced connector")
        pads = fields(fp, "pad")
        if len(pads) != len(nets):
            raise ValueError("missing pads")
        points = []
        for i, (net, pad) in enumerate(zip(nets, pads)):
            if (
                pad[:2] != [net[0], "thru_hole"]
                or single(pad, "net") != net
                or single(pad, "size") != ["1.8", "1.8"]
                or single(pad, "drill") != ["1"]
                or single(pad, "at") != ["0", f"{2.54 * i:.2f}"]
            ):
                raise ValueError("wrong connector pitch, pin, pad or net")
            points.append([str(int(x)), f"{106 + 2.54 * i:.2f}"])
        anchors.append(points)
    for index, segment in enumerate(segments):
        if (
            single(segment, "net") != [nets[index][0]]
            or single(segment, "layer") != ["F.Cu"]
            or single(segment, "width") != ["0.4"]
            or single(segment, "start") != anchors[0][index]
            or single(segment, "end") != anchors[1][index]
        ):
            raise ValueError("missing, crossed or misassigned monitor trace")
    return {
        "scope": "straight-through connector geometry only",
        "status": "PASS",
        "pads": 2 * len(nets),
        "tracks": len(segments),
        "nominal_pad_gap_mm": 0.74,
        "safety_rated": False,
        "kicad_drc": "NOT_RUN",
    }


def drc(out: Path) -> dict:
    """Optional KiCad 9 DRC adapter. Never load an arbitrary board or plugin."""
    locations = (
        "/usr/bin/kicad-cli",
        "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
    )
    exe = next((p for p in locations if Path(p).is_file()), None)
    if not exe:
        raise FileNotFoundError("KiCad 9 CLI unavailable")
    out = out.absolute()
    out.mkdir(parents=True, exist_ok=False)
    version = _run([exe, "version"], out).strip()
    if not version.startswith("9."):
        raise ValueError("expected KiCad CLI 9.x")
    board = out / "monitor.kicad_pcb"
    board.write_text(_board())
    report = out / "drc.json"
    _run(
        [
            exe,
            "pcb",
            "drc",
            "--format",
            "json",
            "--severity-error",
            "--exit-code-violations",
            "-o",
            report,
            board,
        ],
        out,
    )
    drc_report = json.loads(report.read_bytes())
    if drc_report["violations"] != [] or drc_report["unconnected_items"] != []:
        raise ValueError("review layout violations")
    return {"scope": "error-level DRC only", "version": version, "status": "REVIEW"}


def _wiring() -> str:
    labels = []
    for index, (net, pin, endpoint) in enumerate(HARNESS, 1):
        y = 121 + (index - 1) * 37
        color = (
            "#9d4b0c"
            if index == 1
            else "#3f5166"
            if index == 2
            else "#006676"
            if index < 7
            else "#644594"
        )
        labels.extend(
            [
                f'<text x="45" y="{y + 6}">{endpoint}</text>',
                f'<path d="M310 {y} H825" stroke="{color}" stroke-width="2"/>',
                f'<rect x="476" y="{y - 12}" width="174" height="24" fill="#ffffff"/>',
                (
                    f'<text text-anchor="middle" x="563" y="{y + 5}" fill="{color}" '
                    f'font-weight="bold">{net}</text>'
                ),
                f'<text x="837" y="{y + 6}">J1.{index}  →  {pin}</text>',
                f'<text x="317" y="{y - 5}" font-size="13">J2.{index}</text>',
            ]
        )
    return (
        """<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="660" viewBox="0 0 1000 660">
<title>PicoSCARA diagnostic harness and power domains</title>
<rect width="1000" height="660" fill="#ffffff"/>
<g font-family="Helvetica,Arial,sans-serif" font-size="16" fill="#203454">
<text x="28" y="38" font-size="26" font-weight="bold">PicoSCARA   /   Monitor harness</text>
<text x="28" y="70">Isolated 5 V sensing domain</text><text x="810" y="70">Uno R3 · USB isolated</text>
<rect x="28" y="90" width="282" height="320" fill="#ebf6f6"/>
<rect x="825" y="90" width="147" height="320" fill="#ebf6f6"/>
"""
        + "\n".join(labels)
        + """
<text x="28" y="444">D2 and D3 use dry auxiliary contacts to GND5. Open indicates a fault. No drive connection.</text>
<path d="M28 471 H972" stroke="#8e4b14" stroke-width="2" stroke-dasharray="6 6"/>
<text x="28" y="503" font-weight="bold">Independent 12 V actuation domain   /   Site design required</text>
<rect x="28" y="520" width="944" height="95" fill="#fff5e7"/>
<text x="46" y="549">Limited supply → site protection and interlocks → protected branches → four CANopen drives</text>
<text x="46" y="587">Site operator station → independent motion controller → isolated drive bus</text>
<text x="28" y="642" font-size="14">Concept only. Verify parts, protection, load retention and stop performance before any physical test.</text>
</g></svg>
"""
    )


def build(spec: dict, out: Path) -> dict:
    """Generate a monitor, controller config and model-specific ROS mock workspace."""
    dimensions(spec)
    if out.is_symlink() or (out.exists() and any(out.iterdir())):
        raise FileExistsError("use a fresh controls directory")
    out.mkdir(parents=True, exist_ok=True)
    rows, report = host_regression()
    for part in ("monitor", "host", "ros_ws"):
        shutil.copytree(
            ASSETS / part,
            out / part,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    shutil.copyfile(ASSETS / "ACCEPTANCE.md", out / "ACCEPTANCE.md")
    (out / "wiring.svg").write_text(_wiring(), encoding="utf-8")
    (out / "monitor.kicad_pcb").write_text(_board(), encoding="utf-8")
    _json(
        out / "board-test.json", _check_board((out / "monitor.kicad_pcb").read_text())
    )
    pins = [f"{i},{net},{pin},{what}" for i, (net, pin, what) in enumerate(HARNESS, 1)]
    (out / "harness.csv").write_text(
        "J1_J2_pin,net,uno_pin,endpoint\n" + "\n".join(pins) + "\n"
    )
    (out / "fixture.txt").write_text("\n".join(rows) + "\n")
    _json(out / "monitor-test.json", report)
    config = {
        "profile": "picoscara.monitor/1",
        "domain": "observation only",
        "baud": 115200,
        "sample_hz": 50,
        "monitor": "arduino:avr:uno",
        "geometry": {
            k: spec[k] for k in ("name", "link1_mm", "link2_mm", "cube_mm", "payload_g")
        },
        "actuation": {
            "provider": "external",
            "bus": "CANopen",
            "nominal_volts": 12,
            "supply_allocation_A": 6,
            "axis_allocation_A": 1,
            "enabled": False,
        },
        "joints": {
            axis: {
                "unit": "rad" if i < 2 else "m",
                "lower": JOINTS[axis][0],
                "upper": JOINTS[axis][1],
                "velocity": JOINTS[axis][2],
                "adc": f"A{i}",
                "proposed_node_id": i + 1,
            }
            for i, axis in enumerate(AXES)
        },
    }
    _json(out / "monitor.json", config)
    return {
        "firmware_fixture": report["status"],
        "target": config["monitor"],
        "configuration_sha256": hashlib.sha256(
            (out / "monitor.json").read_bytes()
        ).hexdigest(),
        "scope": "host HAL regression and design generation",
        "ros_runtime": "NOT_RUN",
        "kicad_drc": "NOT_RUN",
        "physical": "BLOCKED",
    }


def replay_simulation(reference: bytes) -> dict:
    """Round-trip a simulated trajectory through the 10-bit ADC and C++ serial protocol."""
    samples = hardware._reference(reference)
    if len(samples) < 3:
        raise ValueError("simulation reference too short")
    adc = "".join(
        " ".join(
            str(round(102 + 820 * (value - lo) / (hi - lo)))
            for value, (lo, hi) in zip(row, hardware.LIMITS)
        )
        + "\n"
        for row in samples
    )
    frames, compiler = _firmware_simulator(adc)
    result = hardware._diagnose(
        frames, {axis: [102, 512, 922] for axis in AXES}, reference
    )
    return {
        "scope": "synthetic ADC loopback through host C++ monitor",
        "physical_authorized": False,
        "status": "HOLD" if result["first_fault_frame"] else "PASS",
        "compiler": compiler,
        "reference_sha256": hashlib.sha256(reference).hexdigest(),
        **result,
    }


def attach_urdf(controls_out: Path, source: Path) -> dict:
    """Only accept the exact model regenerated from this build's geometry."""
    config = json.loads((controls_out / "monitor.json").read_bytes())
    model = urdf(config["geometry"]).encode("utf-8")
    if hardware._file(source, 512 * 1024) != model:
        raise ValueError("model mismatch, regenerate URDF and controls together")
    dest = controls_out / PACKAGE / "config"
    with (dest / "picoscara.urdf").open("xb") as stream:
        stream.write(model)
    digest = hashlib.sha256(model).hexdigest()
    with (dest / "model.sha256").open("x") as stream:
        stream.write(digest + "\n")
    telemetry = source.with_name("telemetry.csv")
    if telemetry.exists():
        report = replay_simulation(hardware._file(telemetry, 3_000_000))
        _json(controls_out / "simulated-adc.json", report)
        if report["status"] != "PASS":
            raise ValueError("simulated ADC monitor fault")
    return {"package": "picoscara_mock", "model_sha256": digest, "runtime": "NOT_RUN"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="task", required=True)
    compile_cmd = sub.add_parser("compile", help="build the monitor only")
    compile_cmd.add_argument("--toolchain", required=True, type=Path)
    compile_cmd.add_argument("--out", required=True, type=Path)
    sub.add_parser("drc", help="KiCad 9 error check").add_argument(
        "--out", required=True, type=Path
    )
    args = parser.parse_args()
    print(
        json.dumps(
            compile_board(args.toolchain, args.out)
            if args.task == "compile"
            else drc(args.out),
            indent=2,
        )
    )
