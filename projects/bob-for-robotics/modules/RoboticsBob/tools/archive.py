"""Archive only the reviewed inventory, with fixed metadata and stable order."""

import hashlib, zipfile, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
raw = (root / "SHA256SUMS").read_bytes()
with zipfile.ZipFile(
    sys.argv[1], "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9
) as z:
    for line in raw.decode().splitlines() + [
        hashlib.sha256(raw).hexdigest() + "  SHA256SUMS"
    ]:
        checksum, name = line.split("  ", 1)
        path = root / name
        if path.resolve() != path or not path.is_relative_to(root):
            raise ValueError(name)
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError("stale " + name)
        i = zipfile.ZipInfo("roboticsbob/" + name, (2026, 12, 20, 0, 0, 0))
        i.external_attr = 0o100644 << 16
        z.writestr(i, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
