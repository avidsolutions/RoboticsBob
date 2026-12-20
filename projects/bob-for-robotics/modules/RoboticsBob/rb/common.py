"""Bounded local data IO. Never deserialize Python or accept executable tool names."""

from __future__ import annotations
import hashlib, json, math
from pathlib import Path
from typing import TypedDict
from partner import parse

VERSION = "3.0.0-alpha.1"


class Spec(TypedDict):
    name: str
    link1_mm: int
    link2_mm: int
    payload_g: int
    cube_mm: int


def require(ok: bool, message: str):
    if not ok:
        raise ValueError(message)


def number(x, lo, hi):
    require(
        type(x) in (int, float) and lo <= x <= hi and math.isfinite(x),
        "number out of bounds",
    )
    return float(x)


def canonical(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def put(path: Path, value):
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return value


def read(path: Path):
    require(
        not path.is_symlink() and path.is_file() and path.stat().st_size <= 524288,
        "expected a small regular JSON file",
    )
    return parse(path.read_bytes())


def files(directory: Path):
    result = {}
    for p in sorted(directory.rglob("*")):
        require(not p.is_symlink(), "symlinks forbidden")
        if p.is_dir():
            continue
        require(p.is_file() and p.stat().st_size < 64 * 1024 * 1024, "invalid artifact")
        result[p.relative_to(directory).as_posix()] = sha(p.read_bytes())
    return result
