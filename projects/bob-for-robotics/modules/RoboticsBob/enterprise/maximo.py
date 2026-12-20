"""Bounded Maximo Manage request adapter and a transactional, disconnected REST twin.

There is no implicit transport, credential discovery or approval. Review requests
outside the planner. Only the site-controlled gateway supplies a network sender.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import parse_qs, urlencode, urlsplit

from partner import parse
from rb.common import canonical, require, sha

ASSET = "/maximo/api/os/mxapiasset"
ORDER = "/maximo/api/os/mxapiwodetail"
SELECT = "siteid,assetnum,status"
WO_SELECT = SELECT + ",wonum,description,worktype"
ACTIVE = {"WAPPR", "APPR", "INPRG", "COMP"}
FINAL = {"CLOSE", "CAN"}
CHANGES = {"WAPPR": {"APPR"}, "APPR": {"INPRG"}, "INPRG": {"COMP"}, "COMP": {"CLOSE"}}
PREFIX = "RB ROTATION"
TAG = re.compile(r"RB ROTATION (?:DETECTED|REWORK|VERIFIED) [0-9a-f]{64}")
AUTH_DOMAIN = b"roboticsbob/maximo/gateway/v1\x00"


def identifier(value: str) -> str:
    require(
        type(value) is str and re.fullmatch(r"[A-Z0-9][A-Z0-9-]{0,23}", value),
        "invalid asset identifier",
    )
    return value


def resource_id(href: str) -> str:
    """Never route to an authority, host, query or path supplied by an API."""
    require(type(href) is str and len(href) <= 512, "missing work order URI")
    parts = urlsplit(href)
    match = re.fullmatch(
        r"/maximo/(?:api|oslc)/os/mxapiwodetail/([a-zA-Z0-9_-]{1,128})", parts.path
    )
    require(match and not parts.query and not parts.fragment, "unknown work order URI")
    return match.group(1)


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    headers: tuple[tuple[str, str], ...]
    payload: bytes = b""

    def packet(self):
        return {
            "method": self.method,
            "path": self.path,
            "headers": dict(self.headers),
            "body": parse(self.payload) if self.payload else None,
        }

    @property
    def digest(self) -> str:
        return sha(canonical(self.packet()))


@dataclass(frozen=True)
class Response:
    code: int
    body: bytes


class Transport(Protocol):
    def __call__(self, req: Request) -> Response: ...


def query(site: str, asset: str, orders=False) -> Request:
    where = f'siteid="{identifier(site)}" and assetnum="{identifier(asset)}"'
    path = ORDER if orders else ASSET
    q = urlencode(
        {
            "lean": 1,
            "oslc.where": where,
            "oslc.select": WO_SELECT if orders else SELECT,
            "oslc.pageSize": 100,
        }
    )
    return Request("GET", path + "?" + q, (("Accept", "application/json"),))


def change(
    site: str, asset: str, stage: str, evidence: str, prior: dict | None = None
) -> Request:
    """New service work order or evidence reference on an RB-managed order."""
    identifier(site)
    identifier(asset)
    desc = f"{PREFIX} {stage} {evidence}"
    require(
        TAG.fullmatch(desc) and type(evidence) is str and type(stage) is str,
        "invalid finding",
    )
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "properties": WO_SELECT,
    }
    body = {"description": desc}
    key = {"site": site, "asset": asset, "stage": stage, "evidence": evidence}
    path = ORDER
    if prior is None:
        require(stage == "DETECTED", "cannot create without a detection")
        body.update(siteid=site, assetnum=asset, worktype="CM")
    else:
        validate_order(prior, site, asset)
        require(
            prior["worktype"] == "CM"
            and TAG.fullmatch(prior["description"])
            and prior["status"]
            in ({"APPR", "WAPPR", "INPRG"} if stage == "DETECTED" else {"INPRG"}),
            "order not eligible",
        )
        path += "/" + resource_id(prior["href"])
        body["_rowstamp"] = prior["_rowstamp"]
        key["order"] = prior["wonum"]
        headers.update({"x-method-override": "PATCH", "patchtype": "MERGE"})
    headers["transactionid"] = sha(canonical(key))[:32]
    return Request("POST", path + "?lean=1", tuple(headers.items()), canonical(body))


def validate_order(row: dict, site: str, asset: str):
    require(
        type(row) is dict
        and row.get("assetnum") == asset
        and row.get("siteid") == site,
        "order identity mismatch",
    )
    require(row.get("status") in ACTIVE | FINAL, "unknown site status")
    identifier(row.get("wonum"))
    require(
        type(row.get("description")) is str and type(row.get("worktype")) is str,
        "incomplete order",
    )
    require(
        type(row.get("_rowstamp")) is str
        and re.fullmatch(r"[0-9]{1,32}", row["_rowstamp"]),
        "missing rowstamp",
    )
    resource_id(row.get("href"))


def grant_bytes(audience: str, req: Request, expiry: int) -> bytes:
    return AUTH_DOMAIN + canonical(
        {"audience": audience, "request_sha256": req.digest, "expires": expiry}
    )


def validate_request(req: Request) -> None:
    """Reject even signed requests outside the two read and two write shapes."""
    require(
        type(req) is Request and type(req.path) is str and len(req.path) <= 1024,
        "invalid request",
    )
    if req.method == "GET":
        parts = urlsplit(req.path)
        where = parse_qs(parts.query).get("oslc.where", [""])[0]
        match = re.fullmatch(
            r'siteid="([A-Z0-9-]+)" and assetnum="([A-Z0-9-]+)"', where
        )
        require(
            match and req == query(*match.groups(), orders=parts.path == ORDER),
            "unsupported query",
        )
        return
    require(
        req.method == "POST"
        and type(req.payload) is bytes
        and 1 <= len(req.payload) <= 2048,
        "unsupported write",
    )
    body = parse(req.payload)
    require(
        type(body) is dict
        and req.payload == canonical(body)
        and type(body.get("description")) is str
        and TAG.fullmatch(body["description"]),
        "unsupported evidence",
    )
    if req.path == ORDER + "?lean=1":
        require(
            req
            == change(
                body.get("siteid"),
                body.get("assetnum"),
                "DETECTED",
                body["description"].split()[-1],
            ),
            "unsupported create",
        )
        return
    require(
        re.fullmatch(ORDER + r"/[a-zA-Z0-9_-]{1,128}\?lean=1", req.path)
        and set(body) == {"description", "_rowstamp"}
        and type(body["_rowstamp"]) is str
        and re.fullmatch(r"[0-9]{1,32}", body["_rowstamp"]),
        "unsupported evidence update",
    )
    hdr = dict(req.headers)
    require(
        len(req.headers) == len(hdr) == 6
        and hdr.get("Accept") == "application/json"
        and hdr.get("Content-Type") == "application/json"
        and hdr.get("properties") == WO_SELECT
        and hdr.get("x-method-override") == "PATCH"
        and hdr.get("patchtype") == "MERGE"
        and re.fullmatch(r"[0-9a-f]{32}", hdr.get("transactionid", "")),
        "unsupported headers",
    )


class ReviewedGateway:
    """Injected broker with externally pinned key, audience and durable nonce store.

    A site sender must own TLS, secrets, route validation and service permissions.
    Consume a grant before sending. Timeouts require a reconciliatory read.
    """

    def __init__(
        self,
        audience: str,
        public_key: bytes,
        clock: Callable[[], int],
        grants: Callable[[Request], tuple[int, bytes]],
        sender: Transport,
        store: sqlite3.Connection,
    ):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        self.key = Ed25519PublicKey.from_public_bytes(public_key)
        self.audience = identifier(audience)
        self.grants, self.clock, self.sender, self.store = grants, clock, sender, store
        store.execute(
            "CREATE TABLE IF NOT EXISTS used_grants (receipt TEXT PRIMARY KEY)"
        )

    def __call__(self, req: Request) -> Response:
        from cryptography.exceptions import InvalidSignature

        validate_request(req)
        expiry, sig = self.grants(req)
        now = self.clock()
        if type(expiry) is not int or not now < expiry <= now + 300:
            raise PermissionError("expired or invalid grant")
        msg = grant_bytes(self.audience, req, expiry)
        try:
            self.key.verify(sig, msg)
        except (InvalidSignature, TypeError) as exc:
            raise PermissionError("missing approval for exact request") from exc
        try:
            with self.store:
                self.store.execute("INSERT INTO used_grants VALUES (?)", (sha(msg),))
        except sqlite3.IntegrityError as exc:
            raise PermissionError("grant already consumed") from exc
        return self.sender(req)


class Hold(RuntimeError):
    """Non-retryable decision or ambiguous persistence."""


def decode(response: Response) -> dict:
    if response.code not in (200, 201):
        raise Hold(f"Maximo response {response.code}")
    require(
        isinstance(response.body, bytes) and 0 < len(response.body) <= 524288,
        "invalid Maximo response size",
    )
    obj = parse(response.body)
    require(
        type(obj) is dict and "Error" not in obj and "error" not in obj,
        "invalid Maximo response",
    )
    return obj


class Maximo:
    def __init__(
        self,
        site: str,
        send: Transport,
        wait: Callable[[int], None],
        incident: Callable[[str, str, dict], None],
    ):
        self.site = identifier(site)
        self.send = send
        self.wait = wait
        self.incident = incident

    def _rows(self, asset: str, orders: bool) -> list[dict]:
        req = query(self.site, asset, orders)
        for attempt in range(3):
            try:
                resp = self.send(req)
                if resp.code not in (429, 502, 503, 504):
                    break
            except TimeoutError:
                pass
            if attempt == 2:
                raise Hold("read retries exhausted")
            delay = 2**attempt
            self.incident(
                "read_backoff", asset, {"delay_s": delay, "attempt": attempt + 1}
            )
            self.wait(delay)
        body = decode(resp)
        rows = body.get("member")
        info = body.get("responseInfo", {})
        require(
            type(rows) is list
            and len(rows) < 100
            and type(info) is dict
            and not info.get("nextPage")
            and not body.get("nextPage")
            and info.get("totalCount", len(rows)) == len(rows),
            "ambiguous or incomplete collection",
        )
        for item in rows:
            require(
                type(item) is dict
                and item.get("siteid") == self.site
                and item.get("assetnum") == asset,
                "foreign site or asset",
            )
            if orders:
                validate_order(item, self.site, asset)
        return rows

    def asset(self, asset: str) -> dict:
        rows = self._rows(asset, False)
        require(
            len(rows) == 1 and rows[0].get("status") == "OPERATING",
            "asset missing, ambiguous or outside inspection profile",
        )
        return rows[0]

    def orders(self, asset: str) -> list[dict]:
        rows = self._rows(asset, True)
        require(len({r["wonum"] for r in rows}) == len(rows), "repeated order")
        return rows

    @staticmethod
    def eligible(rows: list[dict]) -> dict | None:
        active = [r for r in rows if r["status"] in ACTIVE]
        if not active:
            return None
        if (
            len(active) != 1
            or active[0]["worktype"] != "CM"
            or not TAG.fullmatch(active[0]["description"])
        ):
            raise Hold("ambiguous or unmanaged active orders need a planner")
        return active[0]

    def record(
        self, asset: str, stage: str, evidence: str, expected: dict | None
    ) -> dict:
        """At most one submit. Always read back. Never infer success from HTTP status."""
        req = change(self.site, asset, stage, evidence, expected)
        active = self.eligible(self.orders(asset))
        desc = req.packet()["body"]["description"]
        if (
            active
            and active["description"] == desc
            and (expected is None or active["wonum"] == expected["wonum"])
        ):
            self.incident("duplicate_suppressed", asset, {"order": active["wonum"]})
            return active
        if active != expected:
            raise Hold("order changed after approval")
        ambiguous = False
        try:
            resp = self.send(req)
            if resp.code in {409, 502, 503, 504}:
                ambiguous = True
            elif resp.code not in {200, 201, 204}:
                raise Hold(f"write rejected {resp.code}")
        except TimeoutError:
            ambiguous = True
        if ambiguous:
            self.incident("ack_unknown", asset, {"request": req.digest})
            self.wait(2)
        current = self.eligible(self.orders(asset))
        if (
            not current
            or current["description"] != desc
            or expected
            and (
                current["wonum"] != expected["wonum"]
                or current["_rowstamp"] == expected["_rowstamp"]
            )
        ):
            raise Hold("write not reconciled, do not blindly resubmit")
        if ambiguous:
            self.incident("ack_reconciled", asset, {"order": current["wonum"]})
        return current


class LocalManage:
    """Fixture for a narrow object-structure profile. Never sends network traffic."""

    def __init__(self, db: sqlite3.Connection, site: str = "PLANT1"):
        self.db = db
        self.site = identifier(site)
        self.read_delays = 0
        self.lose_ack = False
        self.requests = []
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS assets (asset TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS work (id INTEGER PRIMARY KEY, asset TEXT, stage TEXT, note TEXT, rev INTEGER);
        CREATE UNIQUE INDEX IF NOT EXISTS active_per_asset ON work(asset) WHERE stage NOT IN ('CLOSE','CAN');
        CREATE TABLE IF NOT EXISTS transactions (tid TEXT PRIMARY KEY);
        """)

    def seed(self, asset: str, existing=False):
        identifier(asset)
        with self.db:
            self.db.execute("INSERT INTO assets VALUES (?)", (asset,))
            for stage in ("CLOSE", "APPR") if existing else ("CLOSE",):
                note = (
                    PREFIX
                    + " "
                    + ("VERIFIED" if stage == "CLOSE" else "DETECTED")
                    + " "
                    + sha(canonical([asset, stage]))
                )
                self.db.execute(
                    "INSERT INTO work(asset,stage,note,rev) VALUES(?,?,?,1)",
                    (asset, stage, note),
                )

    def _rows(self, asset: str):
        return [
            {
                "siteid": self.site,
                "assetnum": a,
                "wonum": "W" + str(i),
                "status": status,
                "description": note,
                "worktype": "CM",
                "href": ORDER + "/" + str(i),
                "_rowstamp": str(rev),
            }
            for i, a, status, note, rev in self.db.execute(
                "SELECT * FROM work WHERE asset=? ORDER BY id", (asset,)
            )
        ]

    def transition(self, order: dict, target: str):
        """Simulates a decision by a separate site workflow, never an API status write."""
        require(
            target in CHANGES.get(order["status"], set()), "invalid status transition"
        )
        with self.db:
            cur = self.db.execute(
                "UPDATE work SET stage=?,rev=rev+1 WHERE id=? AND asset=? AND stage=? AND rev=? AND note=?",
                (
                    target,
                    resource_id(order["href"]),
                    order["assetnum"],
                    order["status"],
                    order["_rowstamp"],
                    order["description"],
                ),
            )
            if cur.rowcount != 1:
                raise Hold("lost status update")

    def __call__(self, req: Request) -> Response:
        validate_request(req)
        resp = self._handle(req)
        self.requests.append(
            {"request": req.packet(), "sha256": req.digest, "response": resp.code}
        )
        if req.method == "POST" and self.lose_ack and resp.code == 201:
            self.lose_ack = False
            self.requests[-1]["client_observed"] = "TIMEOUT"
            raise TimeoutError("simulated lost response")
        return resp

    def _handle(self, req: Request) -> Response:
        if req.method == "GET":
            if self.read_delays:
                self.read_delays -= 1
                return Response(503, b"")
            for (a,) in self.db.execute("SELECT asset FROM assets ORDER BY asset"):
                if req == query(self.site, a):
                    return Response(
                        200,
                        canonical(
                            {
                                "member": [
                                    {
                                        "siteid": self.site,
                                        "assetnum": a,
                                        "status": "OPERATING",
                                    }
                                ]
                            }
                        ),
                    )
                if req == query(self.site, a, True):
                    return Response(200, canonical({"member": self._rows(a)}))
            return Response(404, b"")
        if req.method != "POST":
            return Response(405, b"")
        hdr = dict(req.headers)
        tid = hdr.get("transactionid")
        body = parse(req.payload)
        if not re.fullmatch(r"[0-9a-f]{32}", tid or "") or not TAG.fullmatch(
            body.get("description", "")
        ):
            return Response(400, b"")
        try:
            with self.db:
                self.db.execute("INSERT INTO transactions VALUES (?)", (tid,))
                if req.path == ORDER + "?lean=1":
                    if (
                        body.get("siteid") != self.site
                        or set(body)
                        != {"siteid", "assetnum", "worktype", "description"}
                        or body["worktype"] != "CM"
                    ):
                        raise Hold("unsupported create shape")
                    if not self.db.execute(
                        "SELECT 1 FROM assets WHERE asset=?", (body["assetnum"],)
                    ).fetchone():
                        raise Hold("unknown asset")
                    self.db.execute(
                        "INSERT INTO work(asset,stage,note,rev) VALUES(?,'WAPPR',?,1)",
                        (body["assetnum"], body["description"]),
                    )
                    return Response(201, b"")
                match = re.fullmatch(ORDER + r"/([0-9]+)\?lean=1", req.path)
                if (
                    not match
                    or set(body) != {"description", "_rowstamp"}
                    or hdr.get("x-method-override") != "PATCH"
                    or hdr.get("patchtype") != "MERGE"
                ):
                    raise Hold("unsupported update shape")
                cursor = self.db.execute(
                    "UPDATE work SET note=?,rev=rev+1 WHERE id=? AND rev=? AND stage IN ('WAPPR','APPR','INPRG')",
                    (body["description"], match.group(1), body["_rowstamp"]),
                )
                if cursor.rowcount != 1:
                    raise Hold("stale order")
                return Response(200, b"")
        except (sqlite3.IntegrityError, Hold):
            return Response(409, b"")
