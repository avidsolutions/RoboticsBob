"""A fixed offline mobile-robot lab. No device, ROS or external movement interface."""

from __future__ import annotations

import argparse
import csv
import heapq
import json
import math
from pathlib import Path

import engine

from .common import put, require

Point = tuple[int, int]
PathPlan = list[Point]
Grid = dict[Point, bool]  # True is occupied. Absent cells are unknown and impassable.
WIDTH, HEIGHT = 19, 13
CELL = 0.20  # m
RADIUS = 0.06  # m
RAYS = ((1, 0), (0, 1), (-1, 0), (0, -1))
WEST, EAST = (3, 6), (15, 6)
HORIZON = 60


def inside(x: int, y: int) -> bool:
    return 0 <= x < WIDTH and 0 <= y < HEIGHT


def _truth(p: Point) -> bool:
    """Static fixture, consulted only for synthesis and independent scoring."""
    x, y = p
    return (
        x in (0, WIDTH - 1)
        or y in (0, HEIGHT - 1)
        or (x == 9 and y != 6)
        or (y in (4, 8) and (4 <= x <= 6 or 12 <= x <= 14))
    )


def fixture() -> tuple[list[dict], PathPlan]:
    """Fixed survey with wheel bias and an independent overhead marker estimate."""
    route = (
        [(2, y) for y in range(1, 12)]
        + [(2, y) for y in range(10, 5, -1)]
        + [(x, 6) for x in range(3, 17)]
        + [(16, y) for y in range(5, 0, -1)]
        + [(16, y) for y in range(2, 12)]
    )
    previous = route[0]
    samples = []
    for tick, (x, y) in enumerate(route):
        ranges = []
        for k, (dx, dy) in enumerate(RAYS):
            steps = 1
            while not _truth((x + steps * dx, y + steps * dy)):
                steps += 1
            ranges.append(round((steps - 0.5) * CELL + 0.002 * math.sin(tick + k), 6))
        scan = {
            "header": {"frame_id": "laser", "stamp": {"sec": tick, "nanosec": 0}},
            "angle_min": 0.0,
            "angle_increment": math.pi / 2,
            "angle_max": 3 * math.pi / 2,
            "range_min": 0.05,
            "range_max": 4.0,
            "ranges": ranges,
        }
        samples.append(
            {
                "wheel_delta_m": [
                    (x - previous[0]) * CELL + 0.004,
                    (y - previous[1]) * CELL - 0.003,
                ],
                "marker_m": [
                    x * CELL + 0.008 * math.sin(tick),
                    y * CELL + 0.008 * math.cos(tick),
                ],
                "scan": scan,
            }
        )
        previous = x, y
    return samples, route


def _pair(values, maximum):
    require(
        type(values) is list
        and len(values) == 2
        and all(type(v) in (float, int) and abs(v) <= maximum for v in values),
        "invalid motion or marker sample",
    )
    return values


def map_scans(samples: list[dict]) -> tuple[Grid, list[dict]]:
    """Two scalar Kalman filters followed by grid raycasting with contradiction checks."""
    require(type(samples) is list and 1 <= len(samples) <= 512, "invalid trace length")
    occupancy = {}
    estimates = []
    fused = [2 * CELL, CELL]
    dead = fused[:]
    variance = 0.01**2

    def observe(point, occupied):
        require(inside(*point), "range ray left map")
        require(
            point not in occupancy or occupancy[point] == occupied,
            "conflicting occupancy, review localization and ranges",
        )
        occupancy[point] = occupied

    for tick, sample in enumerate(samples):
        require(
            type(sample) is dict
            and set(sample) == {"wheel_delta_m", "marker_m", "scan"},
            "expected motion, marker and scan only",
        )
        delta = _pair(sample["wheel_delta_m"], CELL + 0.02)
        marker = _pair(sample["marker_m"], 4.0)
        require(math.hypot(*delta) <= CELL + 0.02, "non-cardinal wheel jump")
        variance += 0.008**2
        gain = variance / (variance + 0.01**2)
        for j in range(2):
            dead[j] += delta[j]
            prediction = fused[j] + delta[j]
            innovation = marker[j] - prediction
            require(abs(innovation) <= 0.045, "marker rejected by innovation threshold")
            fused[j] = prediction + gain * innovation
        variance *= 1 - gain
        x, y = (round(v / CELL) for v in fused)
        require(
            max(abs(fused[j] - v * CELL) for j, v in enumerate((x, y))) <= 0.025,
            "pose not centered in a survey cell",
        )
        observe((x, y), False)
        scan = sample["scan"]
        require(type(scan) is dict, "invalid scan record")
        check = engine.run(
            "inspect",
            {"scan": scan, "expected_frame": "laser", "min_valid_fraction": 1},
        )
        require(
            check["status"] == "REVIEW"
            and check["usable"] == 4
            and check["first_ray_stamp"] == {"sec": tick, "nanosec": 0}
            and scan["angle_min"] == 0
            and scan["angle_increment"] == math.pi / 2,
            "invalid scan frame, epoch, direction or range",
        )
        for (dx, dy), distance in zip(RAYS, scan["ranges"]):
            steps = round(distance / CELL + 0.5)
            require(
                1 <= steps <= max(WIDTH, HEIGHT)
                and abs(distance - (steps - 0.5) * CELL) <= 0.015,
                "invalid ray endpoint",
            )
            for i in range(1, steps + 1):
                observe((x + i * dx, y + i * dy), i == steps)
        estimates.append(
            {
                "tick": tick,
                "odometry_m": dead[:],
                "fused_m": fused[:],
                "posterior_std_m": math.sqrt(variance),
            }
        )
    return occupancy, estimates


def at(plan: PathPlan, t: int) -> Point:
    return plan[min(t, len(plan) - 1)]


def _distance(a: Point, b: Point) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _separation(a: Point, b: Point, c: Point, d: Point) -> float:
    """Minimum continuous center distance for two simultaneous linear segments."""
    dx, dy = a[0] - c[0], a[1] - c[1]
    vx, vy = b[0] - d[0] - dx, b[1] - d[1] - dy
    denom = vx * vx + vy * vy
    tau = min(1.0, max(0.0, -(dx * vx + dy * vy) / denom)) if denom else 0.0
    return math.hypot(dx + tau * vx, dy + tau * vy) * CELL


def _validate_path(grid: Grid, path: PathPlan):
    require(0 < len(path) <= HORIZON + 1, "empty or overlong path")
    for i, p in enumerate(path):
        require(
            type(p) is tuple
            and len(p) == 2
            and all(type(k) is int for k in p)
            and inside(*p)
            and grid.get(p) is False,
            "unknown, occupied or invalid cell",
        )
        require(i == 0 or _distance(path[i - 1], p) <= 1, "diagonal motion or teleport")


def plan(
    grid: Grid, start: Point, goal: Point, reserved: PathPlan | None = None
) -> PathPlan:
    """Space-time A* with one parked robot, vertex exclusions and edge-swap exclusions."""
    for point in (start, goal):
        _validate_path(grid, [point])
    if reserved is not None:
        _validate_path(grid, reserved)
        require(
            start != reserved[0] and goal != reserved[-1],
            "overlapping start or parked goal",
        )
    frontier = [(_distance(start, goal), 0, start)]
    parents = {(start, 0): None}
    while frontier:
        _, t, p = heapq.heappop(frontier)
        if p == goal and (reserved is None or goal not in reserved[t:]):
            state = (p, t)
            result = []
            while state is not None:
                result.append(state[0])
                state = parents[state]
            return result[::-1]
        if t >= HORIZON:
            continue
        for dx, dy in (*RAYS, (0, 0)):
            q = p[0] + dx, p[1] + dy
            key = q, t + 1
            if not inside(*q) or grid.get(q) is not False or key in parents:
                continue
            if reserved is not None:
                previous, following = at(reserved, t), at(reserved, t + 1)
                if q == following or (q == previous and p == following):
                    continue
            parents[key] = p, t
            heapq.heappush(frontier, (t + 1 + _distance(q, goal), t + 1, q))
    raise ValueError("no route within reservation horizon, hold both robots and replan")


def verify(grid: Grid, a: PathPlan, b: PathPlan) -> float:
    """Independent continuous-time moving-disc check including parked goals."""
    for path in (a, b):
        _validate_path(grid, path)
    require(RADIUS < CELL / 2, "insufficient wall clearance")
    gap = (
        min(
            _separation(at(a, i), at(a, i + 1), at(b, i), at(b, i + 1))
            for i in range(max(len(a), len(b)))
        )
        - 2 * RADIUS
    )
    require(gap > 0, "robot collision or edge swap")
    return gap


def _diagram(grid: Grid, a: PathPlan, b: PathPlan) -> str:
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="850" height="660" viewBox="0 0 850 660">',
        '<rect width="850" height="660" fill="#fff"/>',
        '<g font-family="Helvetica,Arial,sans-serif" fill="#1f3248">',
        '<text x="45" y="40" font-size="26" font-weight="bold">Two robots share one narrow crossing</text>',
        '<text x="45" y="70" font-size="16">A travels east. B yields in a side aisle before continuing west.</text>',
    ]
    for x in range(WIDTH):
        for y in range(HEIGHT):
            fill = {True: "#33475b", False: "#e6f2f4", None: "#d4d4d4"}[
                grid.get((x, y))
            ]
            svg.append(
                f'<rect x="{45 + x * 40}" y="{90 + (HEIGHT - y - 1) * 40}" width="39" height="39" fill="{fill}"/>'
            )
    labels = []
    for label, path, color, offset in (("A", a, "#006778", -6), ("B", b, "#b34612", 6)):
        points = [(65 + x * 40, 110 + (HEIGHT - y - 1) * 40 + offset) for x, y in path]
        points_attr = " ".join(f"{x},{y}" for x, y in points)
        svg.append(
            f'<polyline points="{points_attr}" fill="none" stroke="{color}" stroke-width="5" stroke-linejoin="round"/>'
        )
        x, y = points[0]
        labels.append(f'<circle cx="{x}" cy="{y}" r="13" fill="{color}"/>')
        labels.append(
            f'<text x="{x}" y="{y + 5}" text-anchor="middle" font-size="15" fill="white">{label}</text>'
        )
    svg.extend(labels)
    svg.append(
        '<text x="45" y="640" font-size="15">Dark = occupied   ·   Grey = unknown   ·   Pale = observed free   ·   Grid 0.2 m   ·   Routes offset for clarity</text></g></svg>'
    )
    return "\n".join(svg)


def build(out: Path) -> dict:
    samples, truth = fixture()
    grid, poses = map_scans(samples)
    require(
        all(occupied == _truth(k) for k, occupied in grid.items()), "occupancy mismatch"
    )

    def rms(field):
        return math.sqrt(
            sum(
                math.dist(row[field], (x * CELL, y * CELL)) ** 2
                for row, (x, y) in zip(poses, truth)
            )
            / len(poses)
        )

    fused, dead = rms("fused_m"), rms("odometry_m")
    require(fused < 0.02 and fused < dead, "fusion regression")
    a = plan(grid, WEST, EAST)
    naive = plan(grid, EAST, WEST)
    conflicts = [i for i in range(max(len(a), len(naive))) if at(a, i) == at(naive, i)]
    require(bool(conflicts), "expected the independent routes to conflict")
    b = plan(grid, EAST, WEST, a)
    gap = verify(grid, a, b)
    summary = {
        "scope": "synthetic planar lab only",
        "physical_authorized": False,
        "status": "PASS",
        "scans": len(samples),
        "known_cells": len(grid),
        "unknown_cells": WIDTH * HEIGHT - len(grid),
        "incorrect_known_cells": 0,
        "odometry_rmse_m": dead,
        "fused_rmse_m": fused,
        "independent_route_conflict_ticks": conflicts,
        "duration_ticks": max(len(a), len(b)) - 1,
        "minimum_disc_clearance_m": gap,
        "wall_clearance_lower_bound_m": CELL / 2 - RADIUS,
    }
    out.mkdir(parents=True, exist_ok=False)
    put(out / "survey.json", samples)
    put(out / "pose.json", poses)
    put(
        out / "map.json",
        {
            "cell_m": CELL,
            "rows_from_y0": [
                "".join(
                    {True: "#", False: ".", None: "?"}[grid.get((x, y))]
                    for x in range(WIDTH)
                )
                for y in range(HEIGHT)
            ],
        },
    )
    with (out / "schedule.csv").open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["tick", "a_x", "a_y", "b_x", "b_y"])
        for t in range(max(len(a), len(b))):
            writer.writerow([t, *at(a, t), *at(b, t)])
    (out / "routes.svg").write_text(_diagram(grid, a, b), encoding="utf-8")
    return put(out / "summary.json", summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.output), indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"HOLD {exc}\n")
