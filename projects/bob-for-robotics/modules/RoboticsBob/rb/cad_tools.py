"""Optional desktop CAD checks. Tools see fresh copies of local files and fixed scripts."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from .cad_sheets import openscad
from .mechanical import Design, mesh_check

# No source or macros from the project input directory execute. The optional interpreters
# run fixed, bundled code in a fresh temporary working directory.
BLENDER = """
import bpy, json
bpy.ops.wm.read_factory_settings(use_empty=True)
import os
path=os.path.abspath('assembly.stl')
assert bpy.ops.wm.stl_import(filepath=path,global_scale=.001) == {'FINISHED'}
obj = bpy.context.selected_objects[0]
colors = [(0.018,.055,.12,1),(.04,.31,.45,1),(.6,.79,.84,1),(.98,.42,.05,1)]
for i,color in enumerate(colors):
    mat = bpy.data.materials.new("mechanism-%d"%i)
    mat.use_nodes = True
    mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = color
    obj.data.materials.append(mat)
for face in obj.data.polygons:
    z = face.center.z*1000
    face.material_index = (3 if 1.99 <= z <= 26.01 else
                           1 if 104.99 <= z <= 115.01 or 26 < z < 42 else
                           2 if z > 146.99 or 42 < z < 73 else 0)
dest=os.path.abspath('model.glb')
result=bpy.ops.export_scene.gltf(filepath=dest,export_format='GLB')
if result != {'FINISHED'}:
    raise RuntimeError('GLB was not exported')
bpy.ops.wm.read_factory_settings(use_empty=True)
if bpy.ops.import_scene.gltf(filepath=dest) != {'FINISHED'}:
    raise RuntimeError('GLB failed to reload')
meshes=[x for x in bpy.context.scene.objects if x.type=='MESH']
points=[x.matrix_world @ v.co for x in meshes for v in x.data.vertices]
dims=[1000*(max(axis)-min(axis)) for axis in zip(*points)]
with open('result.json','w') as f:
    json.dump(dict(version=bpy.app.version_string,extents_mm=dims,vertices=len(points)),f)
"""
FREECAD = """
import FreeCAD, Part, os, json
s=Part.read(os.path.abspath('assembly.step'))
if s.isNull() or not s.isValid():
    raise ValueError('Invalid STEP')
b=s.BoundBox
with open('result.json','w') as f:
    json.dump(dict(version='.'.join(FreeCAD.Version()[:3]), solids=len(s.Solids),
                   extents_mm=[b.XLength,b.YLength,b.ZLength]), f)
"""


def _read(path: Path, maximum=8_388_608):
    if (
        not path.is_file()
        or path.is_symlink()
        or not 0 < path.stat().st_size <= maximum
    ):
        raise ValueError("Missing, linked or excessive CAD input")
    return path.read_bytes()


def _dims(data: bytes):
    count = int.from_bytes(data[80:84], "little")
    if not count or 84 + 50 * count != len(data):
        raise ValueError("Binary assembly STL is malformed")
    low, high = [math.inf] * 3, [-math.inf] * 3
    for row in struct.iter_unpack("<12fH", data[84:]):
        for i, n in enumerate(row[3:12]):
            if not math.isfinite(n):
                raise ValueError("Nonfinite CAD coordinate")
            low[i % 3], high[i % 3] = min(low[i % 3], n), max(high[i % 3], n)
    return [h - l for h, l in zip(high, low)]


def _invoke(cmd, directory):
    env = {
        "HOME": str(directory),
        "PATH": "/usr/bin:/bin",
        "LANG": "C",
        "TMPDIR": str(directory),
    }
    proc = subprocess.run(
        cmd,
        cwd=directory,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=120,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"{Path(cmd[0]).name} returned {proc.returncode} in isolated check"
        )
    return proc.stdout.decode("utf8", "replace").strip()


def _tool(name):
    candidates = {
        "freecad": ("FreeCADCmd", "freecadcmd"),
        "openscad": ("openscad",),
        "blender": ("blender",),
    }
    if name not in candidates:
        raise ValueError("Unknown checker")
    for exe in candidates[name]:
        path = shutil.which(exe)
        if path and Path(path).is_absolute():
            return path
    if name == "blender":
        from importlib.util import find_spec

        if find_spec("bpy") is not None:
            return sys.executable
    raise FileNotFoundError(f"No local {name} installation")


def check(name: str, source: Path, out: Path):
    exe = _tool(name)
    if (
        out.is_symlink()
        or out.exists()
        or source.is_symlink()
        or (source / "parts").is_symlink()
    ):
        raise ValueError("Use generated inputs and a new, separate output folder")
    generated = {}
    with tempfile.TemporaryDirectory() as folder:
        cwd = Path(folder)
        if name == "openscad":
            # Recreate the trusted parametric program from numeric dimensions only.
            ref = json.loads(_read(source / "assessment.json", 65536))["parts"]
            design = Design.parse(
                {
                    "name": "PicoSCARA",
                    "cube_mm": 20,
                    "payload_g": 10,
                    "link1_mm": ref["upper"]["dims_mm"][0] - 40,
                    "link2_mm": ref["forearm"]["dims_mm"][0] - 40,
                }
            )
            (cwd / "mechanism.scad").write_text(openscad(design))
            result = {"version": _invoke([exe, "--version"], cwd), "triangles": {}}
            for part in ("foot", "column", "upper", "forearm", "finger"):
                filename = part + ".stl"
                _invoke(
                    [
                        exe,
                        "-D",
                        f'part="{part}"',
                        "--export-format",
                        "binstl",
                        "-o",
                        filename,
                        "mechanism.scad",
                    ],
                    cwd,
                )
                result["triangles"][part] = mesh_check(
                    cwd / filename, ref[part]["dims_mm"], ref[part]["volume_mm3"]
                )
                generated[filename] = _read(cwd / filename)
        else:
            stl = _read(source / "assembly.stl")
            expected = _dims(stl)
            if name == "blender":
                (cwd / "assembly.stl").write_bytes(stl)
                (cwd / "convert.py").write_text(BLENDER)
                args = (
                    [exe, "-I", "-B", "convert.py"]
                    if exe == sys.executable
                    else [
                        exe,
                        "--background",
                        "--factory-startup",
                        "--disable-autoexec",
                        "--python-exit-code",
                        "1",
                        "--python",
                        "convert.py",
                    ]
                )
            else:
                (cwd / "assembly.step").write_bytes(_read(source / "assembly.step"))
                (cwd / "verify.py").write_text(FREECAD)
                args = [exe, "verify.py"]
            _invoke(args, cwd)
            result = json.loads(_read(cwd / "result.json", 65536))
            actual = result["extents_mm"]
            if len(actual) != 3 or not all(
                math.isclose(a, b, abs_tol=0.10) for a, b in zip(expected, actual)
            ):
                raise ValueError("Geometry changed scale or bounds in round trip")
            if name == "blender":
                data = _read(cwd / "model.glb")
                if data[:4] != b"glTF" or int.from_bytes(data[8:12], "little") != len(
                    data
                ):
                    raise ValueError("Invalid GLB")
                generated["model.glb"] = data
            elif result["solids"] != 11:
                raise ValueError("Unexpected number of solids")
    result["tool"] = name
    out.mkdir()
    for filename, data in generated.items():
        (out / filename).write_bytes(data)
    (out / "check.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=("blender", "openscad", "freecad"))
    parser.add_argument("mechanical", type=Path)
    parser.add_argument("new_output", type=Path)
    opts = parser.parse_args()
    try:
        print(
            json.dumps(
                check(opts.tool, opts.mechanical, opts.new_output), allow_nan=False
            )
        )
    except (
        OSError,
        RuntimeError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.TimeoutExpired,
    ) as exc:
        sys.exit(f"CAD check stopped: {exc}")
