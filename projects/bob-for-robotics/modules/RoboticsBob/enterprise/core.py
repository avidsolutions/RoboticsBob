"""Strict business counters, approval semantics, signed offline identity and economics."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from rb.common import canonical, number, require, sha

VERSION = "3.1.0-alpha.1"
PROFILES = ("maintenance", "warehouse", "assembly")
ROLES = {
    "inspector": {"inspect"},
    "planner": {"request"},
    "approver": {"approve"},
    "technician": {"repair"},
    "verifier": {"verify"},
    "supervisor": {"close"},
    "dispatcher": {"assign"},
    "operator": {"escalate"},
    "reviewer": {"review"},
}
DOMAIN = b"RoboticsBob/enterprise/review/v1\0"
ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}")


def authorize(role: str, action: str) -> None:
    if type(role) != str or type(action) != str or action not in ROLES.get(role, ()):
        raise PermissionError("role cannot perform this operation")


@dataclass(frozen=True)
class Principal:
    name: str
    role: str
    public_hex: str


class Identities:
    """Organization-provisioned public keys. No supplied prompt can add a role."""

    def __init__(self, identities: list[Principal]):
        self.people = {x.name: x for x in identities}
        require(
            len(self.people) == len(identities) and len(self.people) > 0,
            "duplicate or absent identity",
        )
        keys = set()
        for x in identities:
            require(
                ALIAS.fullmatch(x.name)
                and x.role in ROLES
                and re.fullmatch(r"[a-f0-9]{64}", x.public_hex)
                and x.public_hex not in keys,
                "invalid or reused identity",
            )
            keys.add(x.public_hex)

    def verify(
        self, claim: dict, signature: str, *, now: int, revision: str, action: str
    ):
        require(
            type(claim) == dict
            and set(claim)
            == {"actor", "action", "scope", "revision", "issued", "expires", "nonce"},
            "invalid fields",
        )
        require(
            claim["scope"] == "simulation-report"
            and claim["action"] == action
            and claim["revision"] == revision
            and re.fullmatch("[a-f0-9]{64}", revision),
            "scope or subject mismatch",
        )
        require(
            ALIAS.fullmatch(claim["nonce"])
            and type(claim["expires"]) is int
            and type(claim["issued"]) is int
            and claim["issued"] <= now < claim["expires"] <= claim["issued"] + 3600,
            "review expired or invalid nonce",
        )
        who = self.people.get(claim["actor"])
        if not who:
            raise PermissionError("unrecognized signer")
        authorize(who.role, action)
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(who.public_hex)).verify(
                bytes.fromhex(signature), DOMAIN + canonical(claim)
            )
        except (InvalidSignature, ValueError) as e:
            raise PermissionError("invalid approval signature") from e
        return who.name


def verify_review(trust, review, revision, now):
    """Verify two-party attestation. No equipment, purchase or work order authority."""
    require(
        set(review) == {"verify", "approve"},
        "independent verification and approval required",
    )
    issuer = Identities([Principal(**item) for item in trust])
    people = []
    nonces = set()
    for action in ("verify", "approve"):
        row = review[action]
        require(set(row) == {"claim", "signature"}, "invalid receipt")
        person = issuer.verify(
            row["claim"], row["signature"], now=now, revision=revision, action=action
        )
        require(
            person not in people and row["claim"]["nonce"] not in nonces,
            "duplicate actor or nonce",
        )
        people.append(person)
        nonces.add(row["claim"]["nonce"])
    require(
        review["verify"]["claim"]["issued"] <= review["approve"]["claim"]["issued"],
        "approval out of order",
    )
    return {
        "scope": "simulation-report",
        "receipt": sha(canonical(review)),
        "reviewed_revision": revision,
        "physical_authorized": False,
    }


COUNTS = (
    "attempted",
    "completed",
    "verified",
    "interventions",
    "failures",
    "recovered",
    "defects",
)
QUANTITIES = (
    "downtime_s",
    "busy_s",
    "available_s",
    "elapsed_s",
    "energy_kwh",
    "cost_usd",
    "value_usd",
)


def ratio(top, bottom, scale=1):
    return round(scale * top / bottom, 6) if bottom else None


def economics(record: dict):
    require(
        type(record) == dict and set(COUNTS + QUANTITIES) <= record.keys(),
        "missing outcome counters",
    )
    for k in COUNTS:
        require(
            type(record[k]) is int and 0 <= record[k] <= 10**9, "invalid counter " + k
        )
    for k in QUANTITIES:
        number(record[k], 0, 1e14)
    m = {k: record[k] for k in COUNTS + QUANTITIES}
    require(
        m["verified"] <= m["completed"] <= m["attempted"]
        and m["recovered"] <= m["failures"]
        and m["busy_s"] <= m["available_s"]
        and m["elapsed_s"] > 0,
        "inconsistent denominators",
    )
    return {
        **m,
        "unverified_completions": m["completed"] - m["verified"],
        "completion_pct": ratio(m["completed"], m["attempted"], 100),
        "verified_pct": ratio(m["verified"], m["attempted"], 100),
        "interventions_per_100": ratio(m["interventions"], m["attempted"], 100),
        "recovery_pct": ratio(m["recovered"], m["failures"], 100),
        "utilization_pct": ratio(m["busy_s"], m["available_s"], 100),
        "verified_per_hour": ratio(m["verified"], m["elapsed_s"], 3600),
        "defects_per_100_attempts": ratio(m["defects"], m["attempted"], 100),
        "kwh_per_verified": ratio(m["energy_kwh"], m["verified"]),
        "cost_per_verified_usd": ratio(m["cost_usd"], m["verified"]),
        "modeled_net_usd": round(m["value_usd"] - m["cost_usd"], 4),
        "modeled_operating_return_pct": ratio(
            m["value_usd"] - m["cost_usd"], m["cost_usd"], 100
        ),
        "basis": "synthetic scenario with illustrative inputs, not realized ROI",
    }


def investment(
    reviews=1200, minutes=6, wage=45, realization=0.5, support=18000, setup=36000
):
    for x in (reviews, minutes, wage, support, setup):
        number(x, 0, 1e8)
    number(realization, 0, 1)
    hours = reviews * minutes / 60 * 12
    potential = hours * wage
    cash = potential * realization
    net = cash - support
    return {
        "annual_hours": hours,
        "potential_usd": potential,
        "cash_usd": cash,
        "annual_net_usd": net,
        "break_even_fraction": ratio(support, potential),
        "payback_years": ratio(setup, net) if net > 0 else None,
        "year_one_roi_pct": ratio(net - setup, setup, 100),
        "assumptions": {
            "monthly_reviews": reviews,
            "minutes": minutes,
            "wage_usd": wage,
            "cash_realization": realization,
            "annual_support": support,
            "setup": setup,
        },
        "scope": "illustrative incremental cash flow, existing fleet, excludes taxes, financing and downtime",
    }


@dataclass(frozen=True)
class Robot:
    name: str
    vendor_profile: str
    skills: frozenset[str]
    zone: str
    max_payload_g: int
    available_wh: int
    reserve_wh: int
    status: str
    seen_s: int


class FleetAdapter(Protocol):
    def discover(self) -> tuple[Robot, ...]: ...


@dataclass(frozen=True)
class Mission:
    case: str
    capability: str
    zone: str
    payload_g: int
    demand_wh: int
    deadline_s: int
    environment: str = "simulation"


def allocate(mission: Mission, adapters: list[FleetAdapter], now: int) -> dict:
    """Proposal only. Trusted case definitions supply constraints, never a motion primitive."""
    require(
        type(now) == int
        and now >= 0
        and type(mission) == Mission
        and mission.environment == "simulation",
        "no physical mission route",
    )
    require(
        all(
            type(x) == int and 0 <= x <= 10**9
            for x in (mission.payload_g, mission.demand_wh, mission.deadline_s)
        )
        and mission.demand_wh
        and now < mission.deadline_s,
        "expired or malformed mission",
    )
    require(
        all(
            ALIAS.fullmatch(x) for x in (mission.case, mission.capability, mission.zone)
        ),
        "invalid identifier",
    )
    roster = [row for adapter in adapters for row in adapter.discover()]
    for r in roster:
        require(
            type(r) == Robot
            and all(
                type(s) == str and ALIAS.fullmatch(s)
                for s in (r.name, r.zone, r.vendor_profile, r.status)
            )
            and type(r.skills) == frozenset
            and all(type(s) == str and ALIAS.fullmatch(s) for s in r.skills),
            "invalid robot advertisement",
        )
    require(len(roster) == len({r.name for r in roster}), "ambiguous robot identity")
    viable = []
    for r in roster:
        require(
            all(
                type(x) == int and 0 <= x <= 10**9
                for x in (r.max_payload_g, r.available_wh, r.reserve_wh, r.seen_s)
            )
            and ALIAS.fullmatch(r.name),
            "invalid capability advertisement",
        )
        if (
            r.status == "ready"
            and 0 <= now - r.seen_s <= 10
            and r.zone == mission.zone
            and mission.capability in r.skills
            and r.max_payload_g >= mission.payload_g
            and r.available_wh >= mission.demand_wh + r.reserve_wh
        ):
            viable.append(
                (
                    r.available_wh - mission.demand_wh - r.reserve_wh,
                    r.name,
                    r.vendor_profile,
                )
            )
    if not viable:
        return {
            "status": "ESCALATE",
            "reason": "no eligible robot",
            "physical_authorized": False,
        }
    margin, name, profile = max(viable)
    return {
        "status": "PROPOSED",
        "robot": name,
        "profile": profile,
        "post_reserve_wh": margin,
        "case": mission.case,
        "physical_authorized": False,
    }
