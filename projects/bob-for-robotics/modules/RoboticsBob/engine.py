"""Read-only ROS 2 diagnostics over one exported simulation session."""

import math
import re


def _object(value, required, optional=""):
    if not isinstance(value, dict):
        raise ValueError("Expected an object with " + required)
    missing = set(required.split()) - value.keys()
    if missing:
        raise ValueError("Missing fields " + ", ".join(sorted(missing)))
    if value.keys() - set((required + " " + optional).split()):
        raise ValueError("Unexpected field. Use the documented ROS export.")
    return value


def _array(value, limit):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError(f"Expected an array with at most {limit} entries")
    return value


def _number(value):
    if type(value) not in (int, float) or not -1e38 <= value <= 1e38:
        raise ValueError("Expected a finite sensor value in [-1e38, 1e38]")
    return value


def _name(value, *, topic=False):
    prefix = "/" if topic else ""
    if (
        not isinstance(value, str)
        or len(value) > 256
        or not re.fullmatch(prefix + r"[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*", value)
    ):
        raise ValueError(
            "Expected a resolved topic beginning with /"
            if topic
            else "Expected a relative frame or type name, preserving namespace"
        )
    return value


def _stamp(value):
    _object(value, "sec nanosec")
    sec, ns = value["sec"], value["nanosec"]
    if (
        type(sec) is not int
        or type(ns) is not int
        or not -(2**31) <= sec < 2**31
        or not 0 <= ns < 10**9
    ):
        raise ValueError(
            "Use a ROS timestamp with int32 sec and nanosec in [0, 1000000000)"
        )
    return sec * 10**9 + ns


def _header(header):
    _object(header, "frame_id stamp")
    return _name(header["frame_id"]), _stamp(header["stamp"])


def _report(issues, summary, recovery, review, **evidence):
    return dict(
        status="HOLD" if issues else "REVIEW",
        summary=summary,
        next=recovery if issues else review,
        issues=issues,
        **evidence,
    )


def _match(data):
    _object(data, "publisher subscriber")
    pub, sub = data["publisher"], data["subscriber"]
    for endpoint in (pub, sub):
        _object(endpoint, "topic topic_type reliability durability")
        _name(endpoint["topic"], topic=True)
        _name(endpoint["topic_type"])
    issues = [
        f"{key} mismatch" for key in ("topic", "topic_type") if pub[key] != sub[key]
    ]
    checks = {}
    for key, policies in (
        ("reliability", ("BEST_EFFORT", "RELIABLE")),
        ("durability", ("VOLATILE", "TRANSIENT_LOCAL")),
    ):
        offer, request = pub[key], sub[key]
        if any(
            p not in policies + ("UNKNOWN", "SYSTEM_DEFAULT") for p in (offer, request)
        ):
            raise ValueError(
                f"Unsupported {key} value. Use uppercase ROS policy names."
            )
        if offer not in policies or request not in policies:
            verdict = "unresolved"
        else:
            verdict = (
                "compatible"
                if policies.index(offer) >= policies.index(request)
                else "incompatible"
            )
        checks[key] = dict(offered=offer, requested=request, verdict=verdict)
        if verdict != "compatible":
            issues.append(f"{key} {verdict}")
    return _report(
        issues,
        f"{len(issues)} issue(s) in the endpoint pair across four checks.",
        "Verify resolved names, types and effective policies with the simulator owner. Re-export the pair.",
        "Confirm remaining QoS policies, type hashes and sample delivery in an isolated simulator.",
        publisher_topic=pub["topic"],
        subscriber_topic=sub["topic"],
        publisher_type=pub["topic_type"],
        subscriber_type=sub["topic_type"],
        policies=checks,
        historical_qos_match=not issues and sub["durability"] == "TRANSIENT_LOCAL",
    )


def _inspect(data):
    _object(data, "scan expected_frame min_valid_fraction")
    expected = _name(data["expected_frame"])
    threshold = _number(data["min_valid_fraction"])
    if not 0 < threshold <= 1:
        raise ValueError("min_valid_fraction must be in (0, 1]")
    scan = _object(
        data["scan"],
        "header angle_min angle_max angle_increment range_min range_max ranges",
        "intensities time_increment scan_time",
    )
    frame, _ = _header(scan["header"])
    start, end, step, low, high = (
        _number(scan[key])
        for key in (
            "angle_min",
            "angle_max",
            "angle_increment",
            "range_min",
            "range_max",
        )
    )
    if not 0 <= low < high or not step:
        raise ValueError(
            "Use increasing nonnegative range bounds and a nonzero angle increment"
        )
    for key in ("time_increment", "scan_time"):
        if _number(scan.get(key, 0)) < 0:
            raise ValueError("Scan durations cannot be negative")
    values = _array(scan["ranges"], 65536)
    intensities = _array(scan.get("intensities", []), 65536)
    for intensity in intensities:
        _number(intensity)
    issues = []
    if expected != frame:
        issues.append("frame mismatch")
    if intensities and len(intensities) != len(values):
        issues.append("intensity count differs from ray count")
    # This export profile uses inclusive end angles. Allow float32 rounding.
    if values and not math.isclose(
        start + (len(values) - 1) * step, end, abs_tol=1e-5, rel_tol=1e-6
    ):
        issues.append("ray count disagrees with inclusive end angle")
    usable = [v for v in values if v is not None and low <= _number(v) <= high]
    fraction = len(usable) / len(values) if values else 0
    if fraction < threshold:
        issues.append("insufficient usable rays")
    return _report(
        issues,
        f"{len(usable)} of {len(values)} rays are within the supplied range bounds.",
        "Check frame prefix, units, missing beams and inclusive end angle against the original export.",
        "Check additional scans and use this first-ray stamp and frame for the transform review.",
        frame=frame,
        first_ray_stamp=scan["header"]["stamp"],
        total=len(values),
        usable=len(usable),
        missing=values.count(None),
        outside_bounds=len(values) - len(usable) - values.count(None),
        valid_fraction=fraction,
        min_valid_fraction=threshold,
        observed_range_m=[min(usable), max(usable)] if usable else None,
    )


def _trace(data):
    _object(data, "ancestor sensor stamp tf tf_static")
    root, sensor = _name(data["ancestor"]), _name(data["sensor"])
    when = _stamp(data["stamp"])
    if root == sensor:
        raise ValueError("Choose distinct ancestor and sensor frames")
    edges = {}
    issues = []
    for topic in ("tf_static", "tf"):
        message = _object(data[topic], "transforms")
        for item in _array(message["transforms"], 4096):
            _object(item, "header child_frame_id", "transform")
            parent, stamp = _header(item["header"])
            child = _name(item["child_frame_id"])
            if "transform" in item:
                transform = _object(item["transform"], "translation rotation")
                for key, axes in (("translation", "x y z"), ("rotation", "x y z w")):
                    for value in _object(transform[key], axes).values():
                        _number(value)
            if child not in edges:
                edges[child] = dict(parent=parent, topic=topic, stamps=[stamp])
                continue
            edge = edges[child]
            if parent != edge["parent"] or edge["topic"] != topic:
                issues.append(f"{child} has conflicting parents or sources")
            elif topic == "tf_static":
                issues.append(f"{child} has duplicate static definitions")
            else:
                if stamp <= edge["stamps"][-1]:
                    issues.append(f"{child} has repeated or decreasing time")
                edge["stamps"].append(stamp)
    path = [sensor]
    windows = []
    seen = {sensor}
    while path[-1] != root:
        child = path[-1]
        if child not in edges:
            issues.append(f"missing parent for {child}")
            break
        edge = edges[child]
        if edge["topic"] == "tf":
            start, end = min(edge["stamps"]), max(edge["stamps"])
            windows.append(dict(child=child, first_ns=start, last_ns=end))
            if when < start:
                issues.append(f"requested time precedes {child} history")
            elif when > end:
                issues.append(f"requested time follows {child} history")
        path.append(edge["parent"])
        if path[-1] in seen:
            issues.append("cycle on sensor path")
            break
        seen.add(path[-1])
    # The selected ancestor may itself have a parent in the export.
    current = path[-1]
    while current in edges and not issues:
        current = edges[current]["parent"]
        if current in seen:
            issues.append("cycle above sensor path")
            break
        seen.add(current)
    issues = list(dict.fromkeys(issues))
    return _report(
        issues,
        f"Traced {len(path) - 1} edge(s) from {sensor} with {len(issues)} issue(s).",
        "Check the indicated links and clock epoch. Export both TF streams spanning the same scan.",
        "Confirm a tf2 lookup at the scan timestamp in isolation and review the mounting calibration.",
        sensor_to_parent=path,
        requested_ns=when,
        dynamic_windows=windows,
    )


def _bound(value):
    if isinstance(value, str):
        try:
            value = float(value)
        except ValueError:
            raise ValueError("Expected a numeric URDF limit") from None
    return _number(value)


def _compare(data):
    """Join native RoboticsBob task_routes.inspect_model metadata with a simulated sample."""
    _object(data, "model state")
    model = _object(data["model"], "model movable_joints", "links")
    model_name = _name(model["model"])
    if "links" in model and (type(model["links"]) is not int or model["links"] < 1):
        raise ValueError("Invalid link count")
    state = _object(data["state"], "name position header", "velocity effort")
    header = _object(state["header"], "frame_id stamp")
    if header["frame_id"] != "":
        _name(header["frame_id"])
    _stamp(header["stamp"])
    names = [_name(v) for v in _array(state["name"], 512)]
    if len(set(names)) != len(names):
        raise ValueError("JointState names must be unique")
    for field in ("position", "velocity", "effort"):
        values = _array(state.get(field, []), 512)
        if len(values) != len(names) and (field == "position" or values):
            raise ValueError(f"JointState {field} must align with names")
        for value in values:
            _number(value)
    positions = dict(zip(names, state["position"]))
    issues, rows, seen = [], [], set()
    for joint in _array(model["movable_joints"], 512):
        _object(joint, "name type limits")
        name = _name(joint["name"])
        if name in seen:
            raise ValueError("Duplicate model joint")
        seen.add(name)
        kind = _name(joint["type"])
        limits = _object(joint["limits"], "", "lower upper effort velocity")
        bounds = {key: _bound(v) for key, v in limits.items()}
        if name not in positions:
            issues.append(f"{name} missing from sample")
        elif kind not in ("revolute", "prismatic"):
            issues.append(f"{name} requires separate review for this joint type")
        elif (
            not {"lower", "upper"} <= bounds.keys() or bounds["lower"] > bounds["upper"]
        ):
            issues.append(f"{name} lacks consistent position limits")
        else:
            low, high = bounds["lower"], bounds["upper"]
            current = positions[name]
            within = low <= current <= high
            rows.append(
                dict(
                    name=name,
                    unit="rad" if kind == "revolute" else "m",
                    lower=low,
                    position=current,
                    upper=high,
                    within_limits=within,
                )
            )
            if not within:
                issues.append(f"{name} position outside model limits")
    if not seen:
        issues.append("model has no movable joints")
    for name in sorted(positions.keys() - seen):
        issues.append(f"{name} missing from model")
    return _report(
        issues,
        f"Compared {len(rows)} position(s) with model limits. Found {len(issues)} issue(s).",
        "Check the pinned model revision, units and joint names. Obtain one complete simulation sample.",
        "Have a reviewer check model provenance, tighter constraints and collision geometry separately.",
        model=model_name,
        stamp=header["stamp"],
        comparisons=rows,
    )


def _reconcile(data):
    """Check one recorded scan against its endpoints and requested transform."""
    _object(data, "captures scan_topic match inspect trace")
    captures = _object(data["captures"], "match inspect trace")
    topic = _name(data["scan_topic"], topic=True)
    reports = {
        "match": _match(data["match"]),
        "inspect": _inspect(data["inspect"]),
        "trace": _trace(data["trace"]),
    }
    issues = [
        f"{route} requires review of blocked checks"
        for route, report in reports.items()
        if report["status"] == "HOLD"
    ]
    if len({_name(value) for value in captures.values()}) != 1:
        issues.append("different capture IDs")
    if topic != reports["match"]["publisher_topic"]:
        issues.append("recorded scan topic differs from publisher")
    if reports["match"]["publisher_type"] != "sensor_msgs/msg/LaserScan":
        issues.append("recorded topic must be LaserScan")
    if reports["inspect"]["frame"] != data["trace"]["sensor"]:
        issues.append("scan frame differs from transform sensor")
    if (
        _stamp(reports["inspect"]["first_ray_stamp"])
        != reports["trace"]["requested_ns"]
    ):
        issues.append("transform request differs from first-ray time")
    return _report(
        issues,
        f"Cross-checked three simulation exports for {topic}. Found {len(issues)} issue(s).",
        "Recover the original exports and metadata for one session. Resolve each held check first.",
        "Have a second engineer verify the recording ID, clock epoch and original sample in isolation.",
        captures=captures,
        scan_topic=topic,
        reports=reports,
    )


_HANDLERS = {
    "match": _match,
    "inspect": _inspect,
    "trace": _trace,
    "compare": _compare,
    "reconcile": _reconcile,
}


def run(route: str, data: dict) -> dict:
    if not isinstance(route, str) or route not in _HANDLERS:
        raise ValueError("Use match, inspect, trace, compare or reconcile")
    return _HANDLERS[route](data)
