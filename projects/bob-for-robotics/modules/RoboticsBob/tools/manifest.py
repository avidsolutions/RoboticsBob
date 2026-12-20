"""Produce a deterministic package inventory. Run only in an already reviewed release tree."""

import hashlib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
entries = []
for p in sorted(root.rglob("*")):
    name = p.relative_to(root).as_posix()
    if any(x == ".git" for x in p.parts):
        continue
    if p.is_symlink():
        raise ValueError("no symlinks")
    if p.is_dir() or name == "SHA256SUMS":
        continue
    if (
        p.suffix in (".db", ".pyc", ".pem", ".key")
        or p.name.startswith(".env")
        or "__pycache__" in p.parts
        or ".ruff_cache" in p.parts
        or (name.startswith("reports/") and p.name != ".gitkeep")
    ):
        raise ValueError("unexpected runtime file " + name)
    entries.append(hashlib.sha256(p.read_bytes()).hexdigest() + "  " + name + "\n")
(root / "SHA256SUMS").write_text("".join(entries))
