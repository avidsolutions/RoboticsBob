"""Narrow provider probes. Run from the RoboticsBob directory."""
import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_json(url, env):
    token = os.environ.get(env)
    if not token:
        raise ValueError(f"Set {env} in the local credential environment.")
    req = Request(url, headers={"Authorization": "Bearer " + token, "Accept": "application/json"})
    with build_opener(NoRedirect()).open(req, timeout=12) as res:
        raw = res.read(1_048_577)
    if len(raw) > 1_048_576:
        raise ValueError("Unexpected response size.")
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("Unexpected response schema.")
    return payload


def tripo(task=None, fetch=get_json):
    path = "tasks/" + str(UUID(task)) if task else "account/balance"
    payload = fetch("https://openapi.tripo3d.ai/v3/" + path, "TRIPO_API_KEY")
    data = payload.get("data")
    if payload.get("code") != 0 or not isinstance(data, dict):
        raise ValueError("Tripo returned an unsuccessful result or changed its response shape.")
    required = "status" if task else "balance"
    if required not in data or data[required] is None:
        raise ValueError(f"Missing expected Tripo field: {required}")
    if task and data.get("task_id") != task:
        raise ValueError("Unexpected task ID.")
    fields = ("status", "progress", "files_expired", "files_expire_at") if task else ("balance", "currency", "balance_amount")
    return {k: data[k] for k in fields if k in data}


def onshape(document, fetch=get_json):
    if not re.fullmatch("[a-fA-F0-9]{24}", document):
        raise ValueError("Use the 24-character document ID from the selected Onshape URL.")
    data = fetch("https://cad.onshape.com/api/documents/" + document, "ONSHAPE_OAUTH_TOKEN")
    if data.get("id") != document:
        raise ValueError("Unexpected Onshape document identity.")
    return {"id": document, "verified": "document metadata read"}


def cad_roundtrip():
    import cadquery as cq
    with tempfile.TemporaryDirectory() as tmp:
        step = str(Path(tmp) / "coupon.step")
        coupon = cq.Workplane("XY").box(20, 10, 3)
        cq.exporters.export(coupon, step)
        shape = cq.importers.importStep(step)
        bounds = shape.val().BoundingBox()
        dims = [round(v, 5) for v in (bounds.xlen, bounds.ylen, bounds.zlen)]
        if dims != [20, 10, 3] or len(shape.solids().vals()) != 1:
            raise ValueError("STEP round-trip changed the coupon geometry.")
        return {"scope": "local CAD", "dimensions_mm": dims, "solids": 1}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="op", required=True)
    sub.add_parser("tripo-balance")
    sub.add_parser("tripo-task").add_argument("task_id")
    sub.add_parser("onshape-document").add_argument("document_id")
    sub.add_parser("cad-roundtrip")
    args = parser.parse_args()
    if args.op == "tripo-balance":
        value = tripo()
    elif args.op == "tripo-task":
        value = tripo(args.task_id)
    elif args.op == "onshape-document":
        value = onshape(args.document_id)
    else:
        value = cad_roundtrip()
    print(json.dumps(value, indent=2))


if __name__ == "__main__":
    try:
        main()
    except HTTPError as err:
        sys.exit(f"Provider returned HTTP {err.code}. Check scope, version and quota before retrying.")
    except (ValueError, URLError, TimeoutError, ModuleNotFoundError) as err:
        sys.exit(str(err))
