"""Match engineering outcomes and inspect the selected upstream artifact on demand."""
import hashlib
import json
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

MAX_SOURCE = 256 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_public(url):
    with urllib.request.build_opener(NoRedirect).open(url, timeout=8) as response:
        return response.read(MAX_SOURCE + 1)


def norm(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def resolve(catalog, goal, capability=None):
    words = norm(goal)
    routes = [row for row in catalog.values() if "task" in row]
    if capability:
        if capability not in {r["id"] for r in routes}:
            raise ValueError("Unknown task capability.")
        return [catalog[capability]]
    named = [r for r in routes if words and words in {norm(r["id"]), norm(r["name"])}]
    if named:
        return named
    return [r for r in routes if any(
        all(re.search(r"\b(?:" + slot + r")\b", words) for slot in group)
        for group in r["task"]["matches"])]


def inspect_model(data):
    robot = ET.fromstring(data)
    if robot.tag != "robot":
        raise ValueError("Expected a URDF robot.")
    joints = [{"name": j.get("name"), "type": j.get("type"),
               "limits": dict(j.find("limit").attrib) if j.find("limit") is not None else {}}
              for j in robot.findall("joint") if j.get("type") != "fixed"]
    return {"model": robot.get("name"), "links": len(robot.findall("link")), "movable_joints": joints}


def read_asset(row, checkout, fetch):
    source = row["task"]["source"]
    if checkout is None:
        url = f"https://raw.githubusercontent.com/{source['repository']}/{source['revision']}/{source['path']}"
        data = fetch(url)
    else:
        root = Path(checkout).resolve(strict=True)
        path = (root / source["path"]).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("Reviewed asset must be a file in the selected checkout.")
        with path.open("rb") as handle:
            data = handle.read(MAX_SOURCE + 1)
    if len(data) > MAX_SOURCE or hashlib.sha256(data).hexdigest() != source["sha256"]:
        raise ValueError("Asset differs from the reviewed file. Preserve the project pin and review the difference.")
    evidence = {"scope": "upstream source", "sha256": source["sha256"]}
    if source["path"].endswith(".urdf"):
        evidence["model"] = inspect_model(data)
    else:
        start, end = source["lines"]
        evidence["reference_excerpt"] = "\n".join(data.decode("utf-8-sig").splitlines()[start-1:end])
    return evidence


def task(catalog, goal, capability=None, load=False, checkout=None, fetch=fetch_public):
    rows = resolve(catalog, goal, capability)
    if len(rows) != 1:
        return {"status": "multiple" if rows else "no-match",
                "outcomes": [{"id": row["id"], "outcome": row["task"]["outcome"]} for row in rows]}
    row = rows[0]
    recipe = row["task"]
    source = recipe["source"]
    result = {"status": "selected", "id": row["id"], "outcome": recipe["outcome"], "inputs": recipe["inputs"],
              "steps": recipe["steps"], "accept_when": recipe["accept_when"], "family_skill": row["skill"],
              "reference": f"https://github.com/{source['repository']}/blob/{source['revision']}/{source['path']}",
              "evidence": {"scope": "bundled procedure"}}
    if load or checkout is not None:
        try:
            result["evidence"] = read_asset(row, checkout, fetch)
        except (OSError, ValueError, ET.ParseError) as exc:
            result["source_issue"] = str(exc)
    return result
