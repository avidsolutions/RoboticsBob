"""Read a narrow, explicit local LeRobot v3 feature profile. No network or model loading."""

import argparse, json
from pathlib import Path
from .common import read, require
from .learning import demonstration, clean, collect
from .requirements import validate


def ingest(spec, root: Path):
    import pyarrow.parquet as pq

    validate(spec)
    require(root.resolve() == root.absolute(), "no symlinked datasets")

    def fixed(name):
        p = root / name
        require(
            p.resolve() == p.absolute()
            and p.is_file()
            and p.stat().st_size <= 4_000_000,
            "missing, oversized or linked file",
        )
        return p

    meta = read(fixed("meta/info.json"))
    require(
        meta["codebase_version"] == "v3.0"
        and meta["robot_type"] == "picoscara"
        and meta["fps"] == 50,
        "unsupported dataset",
    )
    for key, labels in (
        ("observation.state", ["x_m", "y_m"]),
        ("action", ["shoulder_rad", "elbow_rad"]),
    ):
        f = meta["features"][key]
        require(
            f["names"] == labels and f["shape"] == [2] and f["dtype"] == "float32",
            "label mismatch",
        )
    path = fixed("data/chunk-000/file-000.parquet")
    pf = pq.ParquetFile(
        path, thrift_string_size_limit=100000, thrift_container_size_limit=4096
    )
    require(
        2 <= pf.metadata.num_rows <= 704
        and pf.metadata.num_rows == meta["total_frames"]
        and pf.num_row_groups < 100
        and sum(
            pf.metadata.row_group(i).total_byte_size for i in range(pf.num_row_groups)
        )
        <= 4_000_000,
        "unsupported data size",
    )
    rows = pf.read(
        columns=[
            "episode_index",
            "frame_index",
            "timestamp",
            "observation.state",
            "action",
            "task_index",
        ]
    ).to_pylist()
    out = []
    last = -1
    for i, row in enumerate(rows):
        ep = row["episode_index"]
        require(type(ep) is int and ep in (last, last + 1) and ep >= 0, "episode gap")
        if ep != last:
            index = 0
        require(
            row["frame_index"] == index and abs(row["timestamp"] - index / 50) < 1e-5,
            "frame or time mismatch",
        )
        stage = row["task_index"]
        require(type(stage) is int and stage in (0, 1), "unsupported stage")
        out.append(
            demonstration(
                spec,
                ("pick", "place")[stage],
                row["observation.state"],
                row["action"],
                "operator",
            )
        )
        last = ep
        index += 1
    require(last + 1 == meta["total_episodes"], "partial episode export")
    clean(spec, collect(spec) + out)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("requirements", type=Path)
    p.add_argument("root", type=Path)
    data = p.parse_args()
    print(
        json.dumps(
            ingest(read(data.requirements)["spec"], data.root.resolve(strict=True)),
            indent=2,
            allow_nan=False,
        )
    )
