"""Metric, planar RGB-D tabletop fixture. No live camera or world access."""

from __future__ import annotations
from pathlib import Path
import math
import cv2 as cv
import numpy as np
from .common import put, require
from .sim import ik, PICK

# 2 pixels/mm on the top plane. Estimate a projective map from calibration points.
TABLE = np.array(
    [[50, 0], [190, 0], [190, 170], [50, 170], [115, 85], [70, 140]], np.float64
)
PIXELS = np.array(
    [[60, 370], [340, 370], [340, 30], [60, 30], [190, 200], [100, 90]], np.float64
)


def calibration(pixels=PIXELS, mm=TABLE):
    src, dst = np.asarray(pixels, dtype=float), np.asarray(mm, dtype=float)
    require(
        src.shape == dst.shape == (6, 2) and np.isfinite([src, dst]).all(),
        "six finite overhead correspondences required",
    )
    h, _ = cv.findHomography(src, dst, 0)
    require(
        h is not None and np.isfinite(h).all() and np.linalg.cond(h) < 1e6,
        "degenerate calibration",
    )
    err = np.linalg.norm(cv.perspectiveTransform(src[None], h)[0] - dst, axis=1)
    require(err.max() < 0.35, "calibration residual too large")
    return h, float(err.max())


def fixture(xy, yaw=0.0):
    image = np.full((400, 400, 3), [52, 49, 46], np.uint8)
    depth = np.full((400, 400), 500, np.uint16)
    center = (xy[0] * 2000 - 40, 370 - xy[1] * 2000)
    box = np.rint(cv.boxPoints((center, (40.0, 40.0), -math.degrees(yaw)))).astype(
        np.int32
    )
    cv.fillConvexPoly(image, box, (12, 142, 245))
    cv.fillConvexPoly(depth, box, 480)
    return image, depth


def locate(image, depth, h):
    require(
        image.shape == (400, 400, 3)
        and image.dtype == np.uint8
        and depth.shape == (400, 400)
        and depth.dtype == np.uint16,
        "RGB-D frame mismatch",
    )
    mask = cv.inRange(
        cv.cvtColor(image, cv.COLOR_BGR2HSV), (7, 150, 130), (26, 255, 255)
    )
    n, labels, stats, centroids = cv.connectedComponentsWithStats(mask)
    require(
        n == 2 and 1480 <= stats[1, cv.CC_STAT_AREA] <= 1850,
        "ambiguous, occluded or missing cube",
    )
    fg = labels == 1
    valid = (depth >= 478) & (depth <= 482)
    require(
        valid[fg].mean() >= 0.95 and np.median(depth[~fg]) == 500, "depth disagreement"
    )
    y, x = np.where(fg & valid)
    pts = cv.perspectiveTransform(np.column_stack((x, y)).astype(float)[None], h)[0]
    cloud = np.column_stack((pts, (500.0 - depth[y, x])))
    # Color centroid and depth-gated centroid must agree before merging.
    color = cv.perspectiveTransform(centroids[1:][None], h)[0, 0]
    coord = cloud[:, :2].mean(axis=0)
    require(np.linalg.norm(color - coord) < 0.4, "RGB and depth masks disagree")
    (_, _), sides, yaw = cv.minAreaRect(pts.astype(np.float32))
    require(min(sides) > 18 and max(sides) < 22, "inconsistent workpiece geometry")
    return {
        "xy_m": ((0.6 * color + 0.4 * coord) / 1000).tolist(),
        "yaw_mod_90_deg": float(yaw % 90),
        "height_mm": float(np.median(cloud[:, 2])),
        "cloud_points": len(x),
    }, cloud


def build(spec, out: Path):
    h, err = calibration()
    obs = []
    for step, xy in enumerate([(0.138, 0.04), (0.139, 0.04), PICK]):
        rgb, z = fixture(xy, sum(ik(spec, *xy)))
        pose, cloud = locate(rgb, z, h)
        if obs:
            require(math.dist(obs[-1]["xy_m"], pose["xy_m"]) < 0.003, "track lost")
        obs.append(pose)
    require(
        cv.imwrite(str(out / "rgb.png"), rgb)
        and cv.imwrite(str(out / "depth-mm.png"), z),
        "failed writing fixture",
    )
    np.savetxt(
        out / "surface-mm.csv",
        cloud,
        header="x_mm,y_mm,z_mm",
        comments="",
        fmt="%.4f",
        delimiter=",",
    )
    pose_error = math.dist(pose["xy_m"], PICK)
    require(pose_error <= 0.00035, "fixture exceeds camera error budget")
    return put(
        out / "observations.json",
        {
            "scope": "synthetic orthographic RGB-D, cube top plane",
            "track": obs,
            "homography_to_mm": h.tolist(),
            "calibration_error_mm": err,
            "centroid_error_m": pose_error,
            "xy_m": pose["xy_m"],
            "opencv": cv.__version__,
        },
    )
