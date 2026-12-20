"""Controlled RGB-D fixtures for a two-cell, change-of-camera experiment."""

from __future__ import annotations

import math
from pathlib import Path

import cv2 as cv
import numpy as np

from rb import sim, vision
from rb.common import number, require

from .assembly_socket import PIN_MM

PROBE = {"origin": [0.12, 0.08], "yaw_rad": 0.026, "shift_m": [0.0025, 0.0215]}
IDENTITY = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]


def project(xy):
    """Simulator-only truth model. Learner receives only sensed and corrected pairs."""
    x = xy[0] - PROBE["origin"][0]
    y = xy[1] - PROBE["origin"][1]
    dx, dy = PROBE["shift_m"]
    c, s = math.cos(PROBE["yaw_rad"]), math.sin(PROBE["yaw_rad"])
    return (0.12 + c * x - s * y + dx, 0.08 + s * x + c * y + dy)


def capture(
    xy,
    yaw,
    *,
    reflective,
    light=1.0,
    glare=0.4,
    clutter=False,
    occluded=False,
    missing=False,
):
    """Direct and diffuse virtual exposures, a depth frame, and optional foreign pixels."""
    require(
        0.55 <= light <= 1.2 and 0.15 <= glare <= 0.65,
        "lighting outside synthetic camera range",
    )
    lit, z = vision.fixture(xy, yaw)
    y, x = np.where(z == 480)
    if missing:
        lit[:] = (52, 49, 46)
        z[:] = 500
    elif occluded:
        remove = x >= np.median(x)
        lit[y[remove], x[remove]] = (52, 49, 46)
        z[y[remove], x[remove]] = 500
    if clutter:
        cv.rectangle(lit, (25, 24), (44, 44), (68, 220, 225), -1)
        cv.rectangle(z, (25, 24), (44, 44), 480, -1)
    diffuse = cv.convertScaleAbs(lit, alpha=light)
    direct = diffuse.copy()
    if reflective:
        stop = np.min(x) + (np.max(x) - np.min(x)) * glare
        direct[(z == 480) & (np.indices(z.shape)[1] <= stop)] = 255
    return direct, diffuse, z


def detect(frames, h, save: Path | None = None):
    """Estimate planar position and route class without the true pose or material label."""
    direct, diffuse, z = frames
    require(
        all(c.shape == (400, 400, 3) and c.dtype == np.uint8 for c in (direct, diffuse))
        and z.shape == (400, 400)
        and z.dtype == np.uint16,
        "bad camera data",
    )
    if save is not None:
        save.mkdir(parents=True, exist_ok=False)
        for file, frame in zip(("direct.png", "diffuse.png", "depth-mm.png"), frames):
            require(cv.imwrite(str(save / file), frame), "missing fixture image")
    n, labels, stats, _centroids = cv.connectedComponentsWithStats(
        ((z >= 478) & (z <= 482)).astype(np.uint8)
    )
    targets = [i for i in range(1, n) if stats[i, cv.CC_STAT_AREA] >= 500]
    if not targets:
        return {"route": "HOLD", "reason": "missing"}
    if len(targets) != 1:
        return {"route": "HOLD", "reason": "ambiguous"}
    mask = labels == targets[0]
    if not 1450 <= np.sum(mask) <= 1850:
        return {"route": "HOLD", "reason": "occluded"}
    # Ignore small clutter first. Re-run the alpha consistency checks on the isolated ROI.
    rgb = diffuse.copy()
    depth = z.copy()
    rgb[~mask] = 0
    depth[~mask] = 500
    try:
        pose, _ = vision.locate(rgb, depth, h)
    except ValueError:
        return {"route": "HOLD", "reason": "depth or color mismatch"}
    glare = (
        np.min(direct[mask], axis=1).astype(float) - np.min(rgb[mask], axis=1) > 140
    ).mean()
    if 0.02 < glare < 0.10:
        return {"route": "HOLD", "reason": "ambiguous material"}
    return {
        "route": "reflective" if glare >= 0.10 else "matte",
        "xy_m": pose["xy_m"],
        "glare_fraction": float(glare),
        "cloud_points": pose["cloud_points"],
    }


def underside(pin_mm):
    """Calibrated virtual underside gauge at 10 pixels/mm."""
    image = np.zeros((140, 160), np.uint8)
    w, h = (round(number(v, 4, 10) * 10) for v in pin_mm)
    image[70 - h // 2 : 70 - h // 2 + h, 80 - w // 2 : 80 - w // 2 + w] = 255
    return image


def gauge(image):
    require(image.shape == (140, 160) and image.dtype == np.uint8, "bad gauge")
    n, _, stats, _ = cv.connectedComponentsWithStats((image > 190).astype(np.uint8))
    require(n == 2, "no unique pin silhouette")
    _, _, w, h, npx = stats[1]
    require(npx == w * h, "damaged pin silhouette")
    measured = [float(w) / 10, float(h) / 10]
    return {
        "pin_mm": measured,
        "route": "insert"
        if max(abs(a - b) for a, b in zip(measured, PIN_MM)) <= 0.15
        else "HOLD",
    }


def corrections(spec, h):
    """12 synthetic demonstrations of operator crosshair correction in the moved camera."""
    points = [(x, y) for x in (0.132, 0.14, 0.148) for y in (0.028, 0.052)] + [
        (x, y) for x in (0.092, 0.10, 0.108) for y in (0.122, 0.138)
    ]
    rows = []
    for xy in points:
        q = sim.ik(spec, *xy)
        measured = detect(capture(project(xy), sum(q), reflective=False), h)
        rows.append(
            {
                "raw_m": measured["xy_m"],
                "corrected_rad": list(q),
                "source": "synthetic_correction",
            }
        )
    return rows


def align(spec, rows):
    """Constrained, least-squares camera correction. No reference transform is used."""
    require(8 <= len(rows) <= 128, "insufficient or oversized registration set")
    raw = []
    labels = []
    for r in rows:
        require(
            isinstance(r, dict)
            and set(r) == {"raw_m", "corrected_rad", "source"}
            and isinstance(r["raw_m"], list)
            and isinstance(r["corrected_rad"], list)
            and r["source"] in ("synthetic_correction", "operator")
            and len(r["raw_m"]) == len(r["corrected_rad"]) == 2,
            "invalid correction",
        )
        x, y = r["raw_m"]
        raw.append([number(x, 0.07, 0.17), number(y, 0.01, 0.17), 1.0])
        labels.append(sim.fk(spec, *r["corrected_rad"]))
    require(len(set(map(tuple, raw))) == len(raw), "duplicate camera sample")
    X = np.asarray(raw)
    Y = np.asarray(labels)
    require(np.linalg.cond(X) < 200, "degenerate camera coverage")
    mean = np.linalg.norm(Y - X[:, :2], axis=1)
    require(max(mean) < 0.030, "requested camera shift outside contract")
    matrix = np.linalg.lstsq(X, Y, rcond=None)[0]
    residuals = np.linalg.norm(X @ matrix - Y, axis=1)
    require(
        max(residuals) <= 0.0005
        and 0.95 < np.linalg.det(matrix[:2]) < 1.05
        and np.linalg.cond(matrix[:2]) < 1.06,
        "inconsistent camera corrections",
    )
    return {
        "transform": matrix.T.round(12).tolist(),
        "max_calibration_error_mm": float(max(residuals) * 1000),
    }


def apply(matrix, raw):
    require(np.shape(matrix) == (2, 3) and len(raw) == 2, "invalid registration shape")
    x, y = raw
    obs = [number(x, 0.07, 0.17), number(y, 0.01, 0.17), 1.0]
    return [sum(number(v, -2, 2) * w for v, w in zip(row, obs)) for row in matrix]
