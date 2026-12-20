"""Offline setup, task selection, and dated evidence for a robotics workspace."""
import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from task_routes import task

HERE = Path(__file__).resolve().parent
CATALOG = {x["id"]: x for x in json.loads((HERE / "integrations/catalog.json").read_text())}
TRACKS = {
    "gripper": (["cadquery", "openscad"], ["phidget", "pyvisa", "botorch", "digit"]),
    "workshop": (["sqlite", "opencv", "apriltag"], ["rosbag2", "tf2", "nav2", "moveit", "realsense"]),
    "concept": (["openscad", "blender"], ["tripo", "onshape", "cadquery"]),
    "simulation": (["ros2", "gazebo"], ["ros2control", "mujoco", "isaacsim"]),
    "learning": (["mcap", "lerobot"], ["torch", "onnx", "mlflow", "dvc"]),
    "fleet": (["mcap", "sqlite"], ["openrmf", "vda5050", "chrony", "otel", "mender"]),
}


def plan(tier, goal):
    if goal not in TRACKS:
        route = task(CATALOG, goal)
        if route["status"] != "selected":
            raise ValueError("Choose a specific engineering outcome. Use robotics.py task for matching outcomes.")
        return {"tier": tier, "goal": goal, "first_check": route["steps"][0],
                "start_with": [route["id"]], "add_when_needed": [], "route": route}
    first, later = TRACKS[goal]
    return {"tier": tier, "goal": goal, "first_check": CATALOG[first[0]]["first_check"],
            "start_with": first[:1] if tier == "beginner" else first,
            "add_when_needed": first[1:] + later if tier == "beginner" else later}


def demo():
    rows = [(1, "seen", "A"), (2, "occluded", "A"), (3, "seen", "B")]
    return [{"event": n, "observation": kind, "site": site,
             "last_seen": next(p for t, action, p in reversed(rows[:n]) if action == "seen"),
             "current": site if kind == "seen" else "unknown"}
            for n, kind, site in rows]


def digest(path):
    with path.open("rb") as source:
        h = hashlib.sha256()
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()


def timestamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Observation time requires a timezone.")
    return dt.astimezone(timezone.utc)


def journal(db, args, now):
    db.execute("""CREATE TABLE IF NOT EXISTS observations (
        integration TEXT, context TEXT, scope TEXT, version TEXT, evidence TEXT,
        digest TEXT, observed TEXT, expires TEXT,
        PRIMARY KEY (integration, context, scope, observed))""")
    if args.op == "record":
        when = timestamp(args.observed) if args.observed else now
        if when > now or args.ttl_hours <= 0:
            raise ValueError("Use a past or present observation time and a positive lifetime.")
        path = args.evidence.resolve(strict=True)
        row = (args.integration, args.context, args.scope, args.version, str(path),
               digest(path), when.isoformat(), (when + timedelta(hours=args.ttl_hours)).isoformat())
        db.execute("INSERT OR IGNORE INTO observations VALUES (?,?,?,?,?,?,?,?)", row)
        old = db.execute("SELECT * FROM observations WHERE integration=? AND context=? AND scope=? AND observed=?",
                         (row[0], row[1], row[2], row[6])).fetchone()
        if old != row:
            raise ValueError("This observation identity already has different evidence.")
        return {"recorded": args.integration, "scope": args.scope, "expires": row[-1]}
    out = []
    seen = set()
    for i, context, scope, version, path, sha, observed, expires in db.execute(
            "SELECT * FROM observations WHERE context=? ORDER BY observed DESC", (args.context,)):
        if (i, scope) in seen:
            continue
        seen.add((i, scope))
        try:
            state = "fresh" if digest(Path(path)) == sha else "evidence-changed"
        except OSError:
            state = "evidence-unavailable"
        if state == "fresh" and now >= timestamp(expires):
            state = "expired"
        out.append({"id": i, "scope": scope, "context": context, "version": version,
                    "state": state, "observed": observed, "expires": expires})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="op", required=True)
    sub.add_parser("demo")
    p = sub.add_parser("plan")
    p.add_argument("tier", choices=("beginner", "expert"))
    p.add_argument("goal", nargs="+")
    t = sub.add_parser("task", help="Resolve a plain-language engineering goal")
    t.add_argument("goal", nargs="+")
    t.add_argument("--capability", choices=sorted(k for k, row in CATALOG.items() if "task" in row))
    source = t.add_mutually_exclusive_group()
    source.add_argument("--load", action="store_true", help="Read the single reviewed public source")
    source.add_argument("--checkout", type=Path, help="Read the selected upstream checkout locally")
    sub.add_parser("show").add_argument("id", choices=sorted(CATALOG))
    for cmd in ("record", "status"):
        j = sub.add_parser(cmd)
        j.add_argument("--db", type=Path, required=True)
        j.add_argument("--context", required=True, help="Versioned alias for this machine, robot or bench")
        if cmd == "record":
            j.add_argument("integration", choices=sorted(CATALOG))
            j.add_argument("--scope", choices=("fixture", "local", "simulation", "live-read", "bench"), required=True)
            j.add_argument("--version", required=True)
            j.add_argument("--evidence", type=Path, required=True)
            j.add_argument("--observed", help="Original ISO 8601 acquisition timestamp with timezone")
            j.add_argument("--ttl-hours", type=float, required=True)
    args = parser.parse_args()
    if args.op == "demo":
        result = demo()
    elif args.op == "plan":
        result = plan(args.tier, " ".join(args.goal))
    elif args.op == "task":
        result = task(CATALOG, " ".join(args.goal), args.capability, args.load, args.checkout)
    elif args.op == "show":
        result = CATALOG[args.id]
    elif args.op == "status" and not args.db.exists():
        result = []
    else:
        with sqlite3.connect(args.db) as db:
            result = journal(db, args, datetime.now(timezone.utc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, OverflowError, sqlite3.Error) as exc:
        sys.exit(str(exc))
