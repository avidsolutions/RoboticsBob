"""Save a local setup profile, inspect dependencies, or resume one bench."""
import argparse
import importlib.metadata
import json
import os
import platform
import shutil
import sqlite3
import sys
from pathlib import Path
from robotics import plan

PACKAGES = {"cadquery": "cadquery", "opencv": "opencv-python", "botorch": "botorch",
            "lerobot": "lerobot", "mcap": "mcap", "torch": "torch", "mujoco": "mujoco",
            "pyvisa": "PyVISA", "dvc": "dvc", "onnx": "onnxruntime", "mlflow": "mlflow"}
TOOLS = {"openscad": "openscad", "blender": "blender", "ros2": "ros2", "rosbag2": "ros2",
         "ros2control": "ros2", "gazebo": "gz", "chrony": "chronyc"}
TOKENS = {"tripo": "TRIPO_API_KEY", "onshape": "ONSHAPE_OAUTH_TOKEN"}


def inventory(ids):
    result = {"host": platform.system(), "architecture": platform.machine(),
              "python": platform.python_version(), "ros_distribution": os.getenv("ROS_DISTRO"),
              "integrations": {}}
    for i in ids:
        if i in PACKAGES:
            try:
                detail = {"python_distribution": PACKAGES[i], "version": importlib.metadata.version(PACKAGES[i])}
            except importlib.metadata.PackageNotFoundError:
                detail = {"distribution_metadata": "absent", "package": PACKAGES[i]}
        elif i in TOOLS:
            detail = {"command": TOOLS[i], "on_path": bool(shutil.which(TOOLS[i]))}
        elif i in TOKENS:
            detail = {"credential_reference_set": bool(os.getenv(TOKENS[i]))}
        elif i == "sqlite":
            detail = {"sqlite_runtime": sqlite3.sqlite_version}
        else:
            detail = {"check": "Use the selected vendor procedure."}
        result["integrations"][i] = detail
    return result


def profile(db, context, tier=None, goal=None):
    db.execute("CREATE TABLE IF NOT EXISTS profiles (context TEXT PRIMARY KEY, tier TEXT NOT NULL, goal TEXT NOT NULL)")
    if tier is not None:
        plan(tier, goal)  # Preserve the previous profile when a new goal is ambiguous.
        db.execute("""INSERT INTO profiles VALUES (?,?,?) ON CONFLICT(context)
            DO UPDATE SET tier=excluded.tier, goal=excluded.goal""", (context, tier, goal))
    row = db.execute("SELECT tier, goal FROM profiles WHERE context=?", (context,)).fetchone()
    if row is None:
        raise ValueError("No saved setup for this context. Use start with a tier and goal.")
    selected = plan(*row)
    return {"context": context, "plan": selected, "installation_evidence": inventory(selected["start_with"]),
            "next": "Run the selected first check and record its output with robotics.py record."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path, help="Local SQLite in an existing private directory")
    parser.add_argument("--context", required=True, help="Versioned bench/workstation alias")
    sub = parser.add_subparsers(dest="op", required=True)
    start = sub.add_parser("start")
    start.add_argument("tier", choices=("beginner", "expert"))
    start.add_argument("goal", nargs="+")
    sub.add_parser("resume")
    args = parser.parse_args()
    if args.op == "resume" and not args.db.is_file():
        raise SystemExit("No saved setup at the selected path.")
    with sqlite3.connect(args.db) as db:
        print(json.dumps(profile(db, args.context, getattr(args, "tier", None), " ".join(args.goal) if args.op == "start" else None), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, sqlite3.Error, OSError) as exc:
        sys.exit(str(exc))
