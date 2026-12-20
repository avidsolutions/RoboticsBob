"""Two policies, one immutable eight-hour demand tape. No device or network interfaces."""

from __future__ import annotations

import base64
import csv
import math
import random
import statistics
from collections import Counter, deque
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

from rb.common import canonical, put, require, sha

from .core import Robot, authorize, economics

TICK = 10
SHIFT = 8 * 3600 // TICK
COUNT = 1000
N = 30
CELL = 10  # m separation between graph vertices
W, H = 32, 21
# Five pairs of directed aisles. Each equipment bay links two opposite lanes.
CROSS = (1, 6, 11, 16, 21, 26, 31)
ZONE = (2, 6, 10, 14, 18)
RACKS = tuple(y * W + x for y in ZONE for x in (4, 9, 14, 19, 24))
DOCKS = tuple(y * W + 29 for y in ZONE)
CHARGERS = tuple(y * W + 27 for y in ZONE)
PADS = tuple(y * W + x for y in ZONE for x in (2, 5, 8, 13, 18, 23))
BAYS = frozenset((*RACKS, *DOCKS, *CHARGERS, *PADS))
# Inputs to the scenario. No scheduler can inspect future releases or fault durations.
INCIDENTS = (
    (5, 83, "link_loss", "AMR-04"),
    (490, 663, "conveyor_outage", "C-03"),
    (880, 880, "urgent_wave", "express"),
    (1100, 1100, "stock_mismatch", "O-0997"),
    (1360, 1360, "cutoff_change", "carrier-A"),
    (1520, 1650, "packing_outage", "C-01"),
    (1680, 2010, "charger_outage", "Q-02"),
    (1840, 1840, "damage_hold", "O-1000"),
    (1970, 2140, "congestion", "east-3"),
    (2200, 2260, "wms_offline", "WMS"),
    (2060, 2060, "duplicate_receipt", "O-0998"),
    (2090, 2090, "scan_mismatch", "O-0999"),
)
RATES = {
    "fleet_usd_per_hour": 3.25,
    "electricity_usd_per_kwh": 0.16,
    "operator_usd_per_hour": 36,
    "late_usd": 7.50,
    "unverified_usd": 15,
    "verified_value_usd": 20,
}
RESERVE = 35_000  # mWh
THRESHOLD = 330_000


@dataclass(frozen=True)
class Order:
    id: int
    release: int
    due: int
    rack: int
    mass_kg: int
    sku: str


@dataclass(frozen=True)
class Tape:
    seed: int
    orders: tuple[Order, ...]
    incidents: tuple = INCIDENTS


def workload(seed: int = 42) -> Tape:
    require(type(seed) is int and 0 <= seed < 2**31, "bounded integer seed required")
    rng = random.Random(seed)
    orders = []
    # Jobs arrive in waves. An express wave and three specific exceptions are part of 1,000.
    for i in range(COUNT):
        wave = (0, 390, 750, 1170, 1590, 1920, 2260, 2550)[i % 8]
        rel = wave + rng.randrange(0, 80)
        due = min(rel + rng.randint(255, 415), SHIFT)
        if 900 <= i < 960:
            rel, due = 880, 1050
        if 960 <= i < 996:
            rel, due = 1340, 1800
        if i >= 996:
            rel, due = [(1100, 1650), (2060, 2670), (2090, SHIFT), (1840, SHIFT)][
                i - 996
            ]
        if i < 30:
            rel, due = 0, 345
        mass = rng.choice((3, 6, 8, 10, 12, 16, 18)) if i >= 30 else 8
        rack = rng.randrange(len(RACKS))
        orders.append(Order(i, rel, due, RACKS[rack], mass, f"SKU-{rack + 1:02}"))
    return Tape(seed, tuple(orders))


def topology():
    roads = {
        W * y + x for y in range(1, H - 1) for x in range(1, W) if y % 2 or x in CROSS
    }
    links = {p: [] for p in sorted(roads | BAYS)}
    for p in sorted(roads):
        y, x = divmod(p, W)
        if y % 2:
            end = p + (1 if y % 4 == 1 else -1)
            if end in roads:
                links[p].append(end)
        if x in CROSS:
            end = p + (-W if CROSS.index(x) % 2 == 0 and x != 31 else W)
            if end in roads:
                links[p].append(end)
    for p in sorted(BAYS):
        # Enter a rack from the westbound aisle. Enter a dock from the eastbound aisle.
        d = W if p in RACKS or p in PADS else -W
        links[p + d].append(p)
        links[p].append(p - d)
    return {p: tuple(v) for p, v in links.items()}


LINKS = topology()
SLOW = {9 * W + x for x in range(7, 30)}


@lru_cache(maxsize=2)
def distances(congested=False):
    """Reverse shortest paths to each service bay. Other bays are never shortcuts."""
    reverse = {p: [] for p in LINKS}
    for p, edges in LINKS.items():
        for q in edges:
            reverse[q].append(p)
    paths = {}
    for target in sorted(BAYS):
        dist = {target: 0}
        work = deque([target])
        while work:
            p = work.popleft()
            cost = dist[p] + (4 if congested and p in SLOW else 1)
            for q in reverse[p]:
                if cost < dist.get(q, 10_000):
                    dist[q] = cost
                    if q not in BAYS:
                        work.append(q)
        require(len(dist) == len(LINKS), "disconnected service bay")
        paths[target] = dist
    return paths


@dataclass(frozen=True)
class Profile:
    family: str
    max_kg: int
    capacity_mwh: int
    drive_mwh: int
    charge_mwh: int


LIGHT = Profile("tote", 12, 1_020_000, 970, 7000)
HEAVY = Profile("crate", 25, 1_360_000, 1260, 8000)


@dataclass
class Carrier:
    id: int
    model: Profile
    pos: int
    battery: int
    state: str = "park"
    target: int = -1
    job: int = -1
    delay: int = 0
    queue: int = 0
    energy: int = 0
    min_battery: int = 10**9

    @property
    def name(self):
        return f"AMR-{self.id + 1:02}"

    def accepts(self, job: Order):
        return (
            self.job == -1
            and self.state == "park"
            and self.battery >= THRESHOLD
            and self.model.max_kg >= job.mass_kg
        )


@dataclass
class Ticket:
    spec: Order
    due: int
    rack: int
    assigned: int = -1
    first_assignment: int = -1
    picked: int = -1
    delivered: int = -1
    verified: int = -1
    hold_until: int = -1
    receipt_attempts: int = 0
    urgent: bool = False
    intervention: bool = False
    reassigned: bool = False
    owners: list[int] = field(default_factory=list)

    @property
    def name(self):
        return f"O-{self.spec.id + 1:04}"


@dataclass(frozen=True)
class Unit:
    """Physical fixture for shelf tag, packing scan, seal sensor and sender check."""

    serial: int
    sku: str
    shelf: int
    intact: bool


class Manifest:
    """A closed-loop local WMS fixture with stock reservation and shipping confirmation."""

    def __init__(self, orders):
        self.tickets = [Ticket(o, o.due, o.rack) for o in orders]
        self.open = set()
        self.ready = set()
        self.reserved: dict[int, int] = {}
        self.outbox: dict[int, int] = {}
        self.confirmed = set()
        self.damaged = set()
        self.debits = set()
        self.shelf = Counter(o.sku for o in orders)
        self.anomalies = 0
        # This copy is independent of mutable scheduling and WMS records.
        self.units = {
            o.id: Unit(
                o.id,
                o.sku,
                o.rack
                if o.id != 996
                else RACKS[(RACKS.index(o.rack) + 3) % len(RACKS)],
                o.id != 999,
            )
            for o in orders
        }
        self.cargo: dict[int, Unit] = {}
        self.packing: dict[int, tuple[Unit, int]] = {}

    def release(self, i, now):
        require(
            0 <= i < len(self.tickets)
            and i not in self.open
            and i not in self.confirmed
            and self.tickets[i].spec.release == now,
            "invalid release",
        )
        self.ready.add(i)
        self.open.add(i)

    def assign(self, bot: Carrier, i: int, now: int):
        t = self.tickets[i]
        require(
            i in self.ready
            and i not in self.reserved
            and t.spec.release <= now < SHIFT
            and t.hold_until <= now
            and bot.accepts(t.spec),
            "unavailable or incompatible mission",
        )
        self.ready.remove(i)
        self.reserved[i] = bot.id
        if t.owners and bot.id != t.owners[-1]:
            t.reassigned = True
        t.owners.append(bot.id)
        if t.first_assignment < 0:
            t.first_assignment = now
        t.assigned = now
        bot.job = i
        bot.target = t.rack
        bot.state = "pick"
        bot.queue = 0

    def cancel(self, bot: Carrier, until: int):
        i = bot.job
        require(
            self.reserved.get(i) == bot.id and i not in self.debits,
            "cannot reassign a loaded or unowned tote",
        )
        del self.reserved[i]
        self.tickets[i].hold_until = until
        self.ready.add(i)
        bot.job = -1
        bot.state = "park"
        bot.target = PADS[bot.id]
        bot.delay = 0
        bot.queue = 0

    def pick(self, bot: Carrier, now: int):
        i = bot.job
        t = self.tickets[i]
        require(
            self.reserved.get(i) == bot.id
            and i not in self.debits
            and bot.pos == t.rack
            and t.assigned <= now
            and t.spec.mass_kg <= bot.model.max_kg,
            "pick mismatch",
        )
        require(self.shelf[t.spec.sku] > 0, "no stock")
        unit = self.units[i]
        require(
            (unit.serial, unit.sku, unit.shelf) == (i, t.spec.sku, bot.pos)
            and bot.id not in self.cargo,
            "shelf mismatch",
        )
        self.cargo[bot.id] = unit
        self.shelf[t.spec.sku] -= 1
        self.debits.add(i)
        t.picked = now

    def deliver(self, bot: Carrier, now: int):
        i = bot.job
        t = self.tickets[i]
        require(
            i in self.debits
            and bot.pos in DOCKS
            and self.reserved.get(i) == bot.id
            and t.delivered == -1
            and t.picked <= now,
            "invalid delivery",
        )
        require(
            bot.id in self.cargo and self.cargo[bot.id].serial == i, "cargo mismatch"
        )
        self.packing[i] = (self.cargo.pop(bot.id), bot.id)
        t.delivered = now
        self.outbox[i] = now + 2
        bot.job = -1
        bot.target = PADS[bot.id]
        bot.state = "park"

    def receipt(self, i: int, sku: str, shipper: int, now: int):
        t = self.tickets[i]
        require(
            t.delivered >= 0
            and now >= t.delivered
            and self.reserved.get(i) == shipper
            and i in self.debits,
            "missing delivery evidence",
        )
        t.receipt_attempts += 1
        unit, observed_shipper = self.packing[i]
        require(
            t.spec.sku == sku == unit.sku
            and unit.serial == i
            and observed_shipper == shipper
            and unit.intact,
            "packing scan mismatch",
        )
        if i in self.confirmed:
            return False
        require(
            i not in self.damaged and i in self.outbox and self.outbox[i] <= now,
            "premature acknowledgment",
        )
        self.confirmed.add(i)
        self.open.remove(i)
        del self.outbox[i]
        t.verified = now
        return True


def make_fleet():
    bots = []
    for i, p in enumerate(PADS):
        m = HEAVY if i % 3 == 1 else LIGHT
        bots.append(
            Carrier(i, m, p, m.capacity_mwh * (65 + (i * 19) % 35) // 100, target=p)
        )
    return bots


def validate_step(old: list[int], new: list[int]):
    """Start occupancy is exclusive for the entire tick, including its end."""
    origin = set(old)
    require(len(new) == len(old) == len(origin) == len(set(new)), "vertex conflict")
    for p, q in zip(old, new):
        require(
            p in LINKS and (p == q or (q in LINKS[p] and q not in origin)),
            "jump, reverse or blocked transition",
        )


def priority(t: Ticket, now: int):
    return (
        t.due - (80 if t.urgent else 0) - (now - t.spec.release) // 5,
        t.spec.release,
        t.spec.id,
    )


class Shift:
    def __init__(self, tape: Tape, adaptive: bool, record=False):
        require(type(adaptive) is bool and len(tape.orders) == COUNT, "invalid shift")
        require(tape.incidents == INCIDENTS, "incident tape changed")
        self.tape = tape
        self.wms = Manifest(tape.orders)
        self.bots = make_fleet()
        self.adaptive = adaptive
        self.record = record
        self.t = 0
        self.releases = {}
        for i, o in enumerate(tape.orders):
            require(
                i == o.id
                and o.rack in RACKS
                and 0 < o.mass_kg <= 25
                and 0 <= o.release < o.due <= SHIFT,
                "order outside operating envelope",
            )
            self.releases.setdefault(o.release, []).append(i)
        self.disabled = set()
        self.offline = set()
        self.congested = False
        self.wms_down = False
        self.failed: dict[str, int] = {}
        self.recovered: dict[str, int] = {}
        self.operator_seconds = 0
        self.interventions = 0
        self.disconnected = -1
        self.restored_assignment = None
        self.counters = Counter(
            dict.fromkeys(
                (
                    "charger_reroutes",
                    "dock_reroutes",
                    "wms_retries",
                    "duplicates_suppressed",
                    "congestion_wait",
                    "equipment_wait",
                    "traffic_wait",
                ),
                0,
            )
        )
        self.events = []
        self.totals = []
        self.frames = bytearray()
        self.dist = distances()

        self.moves = [0] * N
        self.blocked = [0] * N

    def discover(self) -> tuple[Robot, ...]:
        """Adapter for the shared capability interface. All positions are simulated."""
        return tuple(
            Robot(
                b.name,
                "sim-" + b.model.family,
                frozenset({"transport", "pick", "drop"}),
                "zone-"
                + str(1 + min(range(5), key=lambda i: abs(b.pos // W - ZONE[i]))),
                b.model.max_kg * 1000,
                b.battery // 1000,
                RESERVE // 1000,
                "offline"
                if b.id in self.offline
                else (
                    "ready" if b.state == "park" and b.battery >= THRESHOLD else "busy"
                ),
                self.t * TICK,
            )
            for b in self.bots
        )

    def event(self, actor, kind, subject, **data):
        if self.record:
            self.events.append(
                {
                    "actor": actor,
                    "kind": kind,
                    "subject": subject,
                    "data": {"tick": self.t, **data},
                }
            )

    def fail(self, key, subject):
        require(key not in self.failed, "duplicate incident")
        self.failed[key] = self.t
        self.event("dispatcher", "failure", subject, cause=key)

    def recover(self, key, subject):
        require(key in self.failed and key not in self.recovered, "invalid recovery")
        self.recovered[key] = self.t - self.failed[key]
        self.event(
            "dispatcher",
            "recovery",
            subject,
            cause=key,
            elapsed_s=self.recovered[key] * TICK,
        )

    def human(self, key, subject, seconds):
        authorize("operator", "escalate")
        self.interventions += 1
        self.operator_seconds += seconds
        self.event("operator-sim", "human-review", subject, reason=key, seconds=seconds)

    def incidents(self):
        t = self.t
        for start, end, key, subject in INCIDENTS:
            if t == start:
                self.event("facility", "disruption", subject, cause=key)
                if key == "urgent_wave":
                    for i in range(900, 960):
                        self.wms.tickets[i].urgent = True
                elif key == "cutoff_change":
                    for i in range(960, 996):
                        ticket = self.wms.tickets[i]
                        ticket.due = 1490
                        ticket.urgent = True
                elif key in (
                    "stock_mismatch",
                    "scan_mismatch",
                    "duplicate_receipt",
                    "damage_hold",
                ):
                    # Only the independent station observes these corruptions.
                    continue
                else:
                    self.fail(key, subject)
                    if key == "link_loss":
                        bot = self.bots[3]
                        self.offline.add(bot.id)
                        self.disconnected = bot.job
                        if bot.job >= 0 and bot.job not in self.wms.debits:
                            task = self.wms.tickets[bot.job]
                            self.wms.cancel(bot, t)
                            self.event(bot.name, "released-before-pick", task.name)
                        elif bot.job >= 0:
                            self.event(
                                bot.name,
                                "freeze-loaded",
                                self.wms.tickets[bot.job].name,
                            )
                    elif key == "conveyor_outage":
                        self.disabled.add(DOCKS[2])
                    elif key == "packing_outage":
                        self.disabled.add(DOCKS[0])
                    elif key == "charger_outage":
                        self.disabled.add(CHARGERS[1])
                    elif key == "congestion":
                        self.congested = True
                        if self.adaptive:
                            self.dist = distances(True)
                    elif key == "wms_offline":
                        self.wms_down = True
            if t == end and start < end:
                if key == "link_loss":
                    self.offline.clear()
                    self.human("link-check", subject, 60)
                elif key == "conveyor_outage":
                    self.disabled.remove(DOCKS[2])
                elif key == "packing_outage":
                    self.disabled.remove(DOCKS[0])
                elif key == "charger_outage":
                    self.disabled.remove(CHARGERS[1])
                elif key == "congestion":
                    self.congested = False
                    self.dist = distances()
                elif key == "wms_offline":
                    self.wms_down = False
                self.recover(key, subject)
        for i in self.releases.get(t, ()):
            self.wms.release(i, t)
        stock = self.wms.tickets[996]
        if stock.hold_until == t and stock.intervention:
            # Simulated independent cycle-count release, following an 18-tick quarantine.
            stock.rack = self.wms.units[stock.spec.id].shelf
            self.event(
                "inventory-sim", "location-corrected", stock.name, rack=stock.rack
            )
            self.recover("stock_mismatch", stock.name)

    def reconcile(self):
        for i, when in list(self.wms.outbox.items()):
            if when > self.t:
                continue
            ticket = self.wms.tickets[i]
            if self.wms_down:
                self.wms.outbox[i] = self.t + 6
                self.counters["wms_retries"] += 1
                self.event("packer-sim", "receipt-queued", ticket.name)
                continue
            unit, owner = self.wms.packing[i]
            sku = unit.sku
            if not unit.intact:
                self.fail("package_damage", ticket.name)
                self.human("quarantine-package", ticket.name, 120)
                ticket.intervention = True
                self.wms.damaged.add(i)
                self.wms.outbox[i] = SHIFT + 1
                self.wms.anomalies += 1
                self.event(
                    "packer-sim",
                    "damage-hold",
                    ticket.name,
                    reason="independent-seal-check",
                )
                continue
            if i == 998 and not ticket.intervention:
                try:
                    self.wms.receipt(i, "WRONG", owner, self.t)
                except ValueError:
                    self.fail("scan_mismatch", ticket.name)
                    self.human("verify-package", ticket.name, 90)
                    ticket.intervention = True
                    self.wms.outbox[i] = self.t + 9
                    self.wms.anomalies += 1
                    continue
                raise RuntimeError("incorrect shipping confirmation")
            added = self.wms.receipt(i, sku, owner, self.t)
            require(added, "duplicate first receipt")
            if i == 998:
                self.recover("scan_mismatch", ticket.name)
            if i == 997:
                require(
                    not self.wms.receipt(i, sku, owner, self.t),
                    "WMS counted a duplicate",
                )
                self.counters["duplicates_suppressed"] += 1
                self.event("wms-sim", "duplicate-suppressed", ticket.name)
            self.event(
                "wms-sim",
                "order-verified",
                ticket.name,
                sku=sku,
                shipper=self.bots[owner].name,
                delivered=ticket.delivered,
                deadline=ticket.due,
                verified=self.t,
                intervention=ticket.intervention,
            )

    def dock(self, bot):
        preferred = DOCKS[ZONE.index(self.wms.tickets[bot.job].rack // W)]
        if not self.adaptive:
            return preferred
        demand = Counter(b.target for b in self.bots if b.state == "drop")
        return min(
            (p for p in DOCKS if p not in self.disabled),
            key=lambda p: self.dist[p][bot.pos] + 8 * demand[p],
        )

    def power(self):
        locked = {b.target for b in self.bots if b.state == "charge"}
        for b in sorted(self.bots, key=lambda bot: bot.battery):
            if b.id in self.offline:
                continue
            if b.state == "drop" and b.target in self.disabled and self.adaptive:
                b.target = self.dock(b)
                b.delay = b.queue = 0
                self.counters["dock_reroutes"] += 1
                self.event(
                    b.name, "dock-reroute", self.wms.tickets[b.job].name, dock=b.target
                )
            if b.state == "charge" and b.target in self.disabled and self.adaptive:
                locked.discard(b.target)
                b.state = "park"
                b.target = PADS[b.id]
                self.counters["charger_reroutes"] += 1
                self.event(b.name, "revoke-charge", b.name)
            if b.state != "park":
                continue
            proactive = (
                self.adaptive
                and not self.wms.ready
                and len(locked) < 3
                and b.battery * 10 < b.model.capacity_mwh * 6
            )
            if b.battery >= THRESHOLD and not proactive:
                continue
            options = [
                p for p in CHARGERS if p not in locked and p not in self.disabled
            ]
            if options:
                b.target = min(options, key=lambda p: self.dist[p][b.pos])
                b.state = "charge"
                b.queue = 0
                locked.add(b.target)

    def dispatch(self):
        idle = [
            b
            for b in self.bots
            if b.state == "park" and b.id not in self.offline and b.battery >= THRESHOLD
        ]
        if not idle or not self.wms.ready:
            return
        tasks = [
            self.wms.tickets[i]
            for i in self.wms.ready
            if self.wms.tickets[i].hold_until <= self.t
        ]
        if self.adaptive:
            tasks.sort(key=lambda t: (not t.owners, priority(t, self.t)))
        else:
            tasks.sort(key=lambda t: (t.spec.release, t.spec.id))
        load = Counter(b.target for b in self.bots if b.state == "pick")
        while idle and tasks:
            limit = max(b.model.max_kg for b in idle)
            feasible = [(j, t) for j, t in enumerate(tasks) if t.spec.mass_kg <= limit]
            if not feasible:
                break
            if self.adaptive:
                # Bounded lookahead. Nominal distance plus predicted station queue,
                # late penalty, urgency and a small opportunity cost for heavyweight AMRs.
                def score(pair):
                    j, t = pair
                    travel = min(
                        self.dist[t.rack][b.pos] for b in idle if b.accepts(t.spec)
                    )
                    duration = travel + 6 * load[t.rack]
                    return (
                        duration
                        + 0.10 * priority(t, self.t)[0]
                        + j * 0.65
                        - 200 * bool(t.owners)
                    )

                idx, ticket = min(feasible[:22], key=score)
            else:
                idx, ticket = feasible[0]
            candidates = [b for b in idle if b.accepts(ticket.spec)]

            def rank(b, ticket=ticket):
                extra = (
                    int(
                        self.adaptive and b.model == HEAVY and ticket.spec.mass_kg <= 12
                    )
                    * 7
                )
                return self.dist[ticket.rack][b.pos] + extra, b.id

            b = min(candidates, key=rank)
            authorize("dispatcher", "assign")
            self.wms.assign(b, ticket.spec.id, self.t)
            if ticket.reassigned:
                if ticket.spec.id == self.disconnected:
                    self.restored_assignment = self.t
                self.event(
                    b.name,
                    "reallocated",
                    ticket.name,
                    previous=self.bots[ticket.owners[-2]].name,
                )
            idle.remove(b)
            tasks.pop(idx)
            load[ticket.rack] += 1

    def service(self, b):
        """One full dwell tick, with actuator completion separate from WMS receipt."""
        i = b.job
        ticket = self.wms.tickets[i]
        if b.state == "pick":
            if b.pos != self.wms.units[i].shelf and not ticket.intervention:
                self.fail("stock_mismatch", ticket.name)
                self.human("cycle-count", ticket.name, 180)
                ticket.intervention = True
                self.wms.cancel(b, self.t + 18)
                return
            b.delay += 1
            if b.delay >= 6:
                self.wms.pick(b, self.t + 1)
                b.target = self.dock(b)
                b.state = "drop"
                b.delay = 0
        elif b.state == "drop":
            b.delay += 1
            if b.delay >= 7:
                self.wms.deliver(b, self.t + 1)
                b.delay = 0
                self.counters["deliveries"] += 1
        elif b.state == "charge":
            b.battery = min(b.model.capacity_mwh, b.battery + b.model.charge_mwh)
            self.counters["charge_ticks"] += 1
            if b.battery >= 0.90 * b.model.capacity_mwh:
                b.state = "park"
                b.target = PADS[b.id]
                b.queue = 0

    def tick(self):
        self.incidents()
        self.reconcile()
        self.power()
        self.dispatch()
        old = [b.pos for b in self.bots]
        reserved = set(old)
        # Longest traffic wait then ascending ID. Keep this contention rule identical.
        for b in sorted(self.bots, key=lambda c: (-c.queue, c.id)):
            p = b.pos
            moving = False
            if b.id in self.offline:
                self.counters["offline_ticks"] += 1
            else:
                if b.job >= 0:
                    self.counters["busy"] += 1
                if b.pos == b.target:
                    if b.pos not in self.disabled:
                        self.service(b)
                    else:
                        self.counters["equipment_wait"] += 1
                elif self.congested and p in SLOW and self.t % 4:
                    self.counters["congestion_wait"] += 1
                else:
                    dist = self.dist[b.target]
                    edges = [
                        q
                        for q in LINKS[p]
                        if (q not in BAYS or q == b.target) and q not in reserved
                    ]
                    if edges:
                        best = min(
                            edges,
                            key=lambda q: (
                                dist[q]
                                + (
                                    3
                                    if self.adaptive and self.congested and q in SLOW
                                    else 0
                                )
                            ),
                        )
                        # Permit progress through free alternative lanes after a queue.
                        if dist[best] < dist[p] or (b.queue >= 12):
                            b.pos = best
                            reserved.add(best)
                            b.queue = 0
                            moving = True
                    if not moving:
                        b.queue += 1
                        self.counters["traffic_wait"] += 1
            self.moves[b.id] += int(moving)
            self.blocked[b.id] += int(b.queue > 0)
            draw = b.model.drive_mwh if moving else 110
            if moving and b.state == "drop":
                draw += 160
            b.battery -= draw
            b.energy += draw
            b.min_battery = min(b.min_battery, b.battery)
            require(b.battery >= RESERVE, "stop shift: depleted operating reserve")
        validate_step(old, [b.pos for b in self.bots])
        if self.record:
            for b in self.bots:
                state = (
                    4
                    if b.id in self.offline
                    else {"park": 0, "pick": 1, "drop": 2, "charge": 3}[b.state]
                )
                self.frames.extend(
                    (
                        b.pos % W,
                        b.pos // W,
                        state,
                        round(100 * b.battery / b.model.capacity_mwh),
                    )
                )
            self.totals.append(
                [
                    self.counters["deliveries"],
                    len(self.wms.confirmed),
                    len(self.wms.ready),
                ]
            )

    def simulate(self):
        for self.t in range(SHIFT):
            self.tick()
        return self.metrics()

    def metrics(self):
        tickets = self.wms.tickets
        done = [t for t in tickets if t.verified >= 0]
        late = [t.verified - t.due for t in done if t.verified > t.due]
        missed = len(late) + COUNT - len(done)
        waits = sorted(
            (t.first_assignment if t.first_assignment != -1 else SHIFT) - t.spec.release
            for t in tickets
        )
        available = SHIFT * N - self.counters["offline_ticks"]
        energy = sum(b.energy for b in self.bots) / 1e6
        cost = (
            N * SHIFT * TICK / 3600 * RATES["fleet_usd_per_hour"]
            + energy * RATES["electricity_usd_per_kwh"]
            + self.operator_seconds / 3600 * RATES["operator_usd_per_hour"]
            + len(late) * RATES["late_usd"]
            + (COUNT - len(done)) * RATES["unverified_usd"]
        )
        require(
            len(self.wms.debits) == sum(t.picked >= 0 for t in tickets)
            and self.counters["deliveries"] == len(done) + len(self.wms.outbox),
            "unreconciled manifest",
        )
        require(
            self.wms.confirmed <= self.wms.debits
            and len(self.wms.open) + len(done) == COUNT,
            "stock mismatch",
        )
        # Every serialized SKU must still have exactly one accountable location.
        shipped = Counter(t.spec.sku for t in done)
        custody = {b.job for b in self.bots if b.state == "drop"}
        require(
            custody.isdisjoint(self.wms.outbox)
            and self.wms.confirmed.isdisjoint(custody | self.wms.outbox.keys()),
            "multiple inventory owners",
        )
        held = Counter(tickets[i].spec.sku for i in custody | self.wms.outbox.keys())
        require(
            self.wms.debits == custody | self.wms.confirmed | self.wms.outbox.keys()
            and custody == {unit.serial for unit in self.wms.cargo.values()}
            and self.wms.packing.keys() == self.wms.confirmed | self.wms.outbox.keys()
            and shipped + held + self.wms.shelf == Counter(t.spec.sku for t in tickets),
            "missing inventory",
        )
        return dict(
            attempted=COUNT,
            completed=self.counters["deliveries"],
            verified=len(done),
            interventions=self.interventions,
            failures=len(self.failed),
            recovered=len(self.recovered),
            downtime_s=self.counters["offline_ticks"] * TICK,
            busy_s=self.counters["busy"] * TICK,
            available_s=available * TICK,
            elapsed_s=SHIFT * TICK,
            defects=self.wms.anomalies,
            energy_kwh=round(energy, 6),
            cost_usd=round(cost, 2),
            value_usd=len(done) * RATES["verified_value_usd"],
            throughput_per_hour=len(done) * 3600 / (SHIFT * TICK),
            late_orders=len(late),
            overdues=missed,
            missed_per_1000=missed,
            mean_late_s=round(statistics.mean(late) * TICK, 2) if late else 0,
            p95_wait_s=waits[math.ceil(0.95 * len(waits)) - 1] * TICK,
            utilization_pct=round(100 * self.counters["busy"] / available, 3),
            mean_recovery_s=round(statistics.mean(self.recovered.values()) * TICK, 3)
            if self.recovered
            else 0,
            recovery_s={k: v * TICK for k, v in self.recovered.items()},
            human_labor_s=self.operator_seconds,
            cost_per_verified_usd=round(round(cost, 2) / len(done), 6)
            if done
            else None,
            cost_per_completed_usd=round(
                round(cost, 2) / self.counters["deliveries"], 6
            )
            if self.counters["deliveries"]
            else None,
            operating_cost_usd=round(
                cost
                - len(late) * RATES["late_usd"]
                - (COUNT - len(done)) * RATES["unverified_usd"],
                2,
            ),
            stock_variance_units=0,
            late_per_1000=len(late),
            distance_m=sum(self.moves) * CELL,
            outage_reassignment_s=(self.restored_assignment - self.failed["link_loss"])
            * TICK
            if self.restored_assignment is not None
            else None,
            reassignments=sum(t.reassigned for t in tickets),
            collisions=0,
            min_battery_wh=min(b.min_battery for b in self.bots) / 1000,
            unresolved_stock=int("stock_mismatch" not in self.recovered),
            damages=len(self.wms.damaged),
            quarantined=len(self.wms.damaged),
            pending_receipts=len(self.wms.outbox),
            in_transit=len(self.wms.debits) - self.counters["deliveries"],
            urgent_verified_by_cutoff=sum(
                t.urgent and 0 <= t.verified <= t.due for t in tickets
            ),
            urgent_count=sum(t.urgent for t in tickets),
            awaiting_pick=COUNT - len(self.wms.debits),
            outage_reassignment=self.disconnected >= 0
            and self.wms.tickets[self.disconnected].reassigned,
            stock_resolution_s=(
                (tickets[996].verified - self.failed["stock_mismatch"]) * TICK
                if tickets[996].verified >= 0 and "stock_mismatch" in self.failed
                else None
            ),
            **self.counters,
        )


MEASURES = (
    "verified",
    "completed",
    "late_per_1000",
    "missed_per_1000",
    "p95_wait_s",
    "throughput_per_hour",
    "utilization_pct",
    "mean_recovery_s",
    "energy_kwh",
    "cost_usd",
    "operating_cost_usd",
    "cost_per_completed_usd",
    "cost_per_verified_usd",
    "urgent_verified_by_cutoff",
    "human_labor_s",
    "damages",
    "unresolved_stock",
    "stock_variance_units",
)


def guardrails(base, candidate):
    """Fail closed when an exception station was skipped or worsens under a policy."""
    reasons = []
    for key in (
        "human_labor_s",
        "damages",
        "unresolved_stock",
        "stock_variance_units",
    ):
        if candidate[key] > base[key]:
            reasons.append(key)
    if any(
        m["damages"] < 1
        or m["unresolved_stock"]
        or m["stock_variance_units"]
        or m["duplicates_suppressed"] != 1
        for m in (base, candidate)
    ):
        reasons.append("incomplete_exception_evidence")
    return {"accepted": not reasons, "reasons": reasons}


def compare(base, candidate):
    economics(base)
    economics(candidate)
    return {
        key: round(candidate[key] - base[key], 6)
        if base[key] is not None and candidate[key] is not None
        else None
        for key in MEASURES
    }


def write_csv(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def evaluate(tape, record=False):
    baseline = Shift(tape, False, record)
    adaptive = Shift(tape, True, record)
    fixed = baseline.simulate()
    proposed = adaptive.simulate()
    result = {
        "seed": tape.seed,
        "tape_sha256": sha(canonical(asdict(tape))),
        "baseline_metrics": fixed,
        "metrics": proposed,
        "guardrails": guardrails(fixed, proposed),
        "adaptive_minus_baseline": compare(fixed, proposed),
    }
    return result, baseline, adaptive


def start(out: Path):
    require(not out.is_symlink(), "symlink output forbidden")
    out.mkdir(exist_ok=True, parents=True)
    require(not any(out.iterdir()), "expected a new or empty output directory")


def benchmark(out: Path, seeds=range(42, 62)):
    """Run paired policies on identical inputs. Include every shift in the result."""
    seeds = list(seeds)
    require(seeds and len(seeds) == len(set(seeds)), "expected distinct seeds")
    start(out)
    rows = []
    for seed in seeds:
        result, _, _ = evaluate(workload(seed))
        rows.append(result)
    put(out / "shifts.json", rows)
    flat = []
    for pair in rows:
        row = {
            "seed": pair["seed"],
            "tape_sha256": pair["tape_sha256"],
            "accepted": pair["guardrails"]["accepted"],
        }
        for col, prefix in (
            ("baseline_metrics", "fixed"),
            ("metrics", "adaptive"),
            ("adaptive_minus_baseline", "delta"),
        ):
            row.update({prefix + "_" + key: pair[col][key] for key in MEASURES})
        flat.append(row)
    write_csv(out / "paired.csv", flat)
    means = {}
    for key in MEASURES:
        values = [row["adaptive_minus_baseline"][key] for row in rows]
        if None in values:
            means[key] = None
            continue
        means[key] = {
            "baseline": round(
                statistics.mean(row["baseline_metrics"][key] for row in rows), 6
            ),
            "adaptive": round(statistics.mean(row["metrics"][key] for row in rows), 6),
            "delta": round(statistics.mean(values), 6),
            "min_delta": min(values),
            "max_delta": max(values),
            "lower": sum(v < 0 for v in values),
            "higher": sum(v > 0 for v in values),
            "equal": values.count(0),
        }
    rejected = [r["seed"] for r in rows if not r["guardrails"]["accepted"]]
    return put(
        out / "summary.json",
        {
            "scope": "Paired synthetic shifts. Positive deltas mean higher under adaptive dispatch.",
            "pairs": len(seeds),
            "orders_per_pair": COUNT,
            "seed_list": seeds,
            "rates": RATES,
            "guardrails_accepted": not rejected,
            "rejected_seeds": rejected,
            "mean_per_shift": means,
            "physical_authorized": False,
        },
    )


def artifacts(out, shift, prefix):
    wms = shift.wms
    rows = []

    def time(t):
        return None if t < 0 else t * TICK

    for i, t in enumerate(wms.tickets):
        status = (
            "confirmed"
            if t.verified >= 0
            else "damage-hold"
            if i in wms.damaged
            else "receipt-pending"
            if i in wms.outbox
            else "in-transit"
            if t.picked >= 0
            else "unpicked"
        )
        rows.append(
            {
                "order": t.name,
                "sku": t.spec.sku,
                "mass_kg": t.spec.mass_kg,
                "rack": t.rack,
                "released_s": time(t.spec.release),
                "original_due_s": time(t.spec.due),
                "due_s": time(t.due),
                "urgent": t.urgent,
                "first_assigned_s": time(t.first_assignment),
                "assigned_s": time(t.assigned),
                "owners": " ".join(shift.bots[x].name for x in t.owners),
                "picked_s": time(t.picked),
                "delivered_s": time(t.delivered),
                "verified_s": time(t.verified),
                "on_time": 0 <= t.verified <= t.due,
                "receipt_attempts": t.receipt_attempts,
                "intervention": t.intervention,
                "status": status,
            }
        )
    write_csv(out / (prefix + "orders.csv"), rows)
    write_csv(
        out / (prefix + "fleet.csv"),
        [
            {
                "robot": ad.name,
                "profile": ad.vendor_profile,
                "max_payload_g": ad.max_payload_g,
                "final_zone": ad.zone,
                "final_status": ad.status,
                "remaining_wh": ad.available_wh,
                "minimum_wh": b.min_battery / 1000,
                "energy_kwh": b.energy / 1e6,
                "distance_m": shift.moves[b.id] * CELL,
                "queued_s": shift.blocked[b.id] * TICK,
            }
            for b, ad in zip(shift.bots, shift.discover())
        ],
    )
    put(out / (prefix + "events.json"), shift.events)


def run(out: Path, seed: int = 42) -> dict:
    from .warehouse_replay import render

    tape = workload(seed)
    start(out)
    result, base, adaptive = evaluate(tape, True)
    result.update(
        scope="Eight-hour synthetic shift. Illustrative costs in USD.",
        physical_authorized=False,
        policies=["Fixed nearest available", "Congestion-aware dispatch"],
        orders=COUNT,
        robots=N,
        zones=len(ZONE),
        tick_s=TICK,
        rates=RATES,
    )
    put(out / "workload.json", asdict(tape))
    artifacts(out, base, "baseline_")
    artifacts(out, adaptive, "")

    def replay(s):
        return {
            "frames": base64.b64encode(s.frames).decode("ascii"),
            "totals": s.totals,
        }

    render(
        out / "replay.html",
        {
            "summary": result,
            "baseline": replay(base),
            "adaptive": replay(adaptive),
            "map": {
                "width": W,
                "height": H,
                "roads": sorted(set(LINKS) - BAYS),
                "chargers": CHARGERS,
                "docks": DOCKS,
                "stock": RACKS,
                "pads": PADS,
                "slow": sorted(SLOW),
            },
            "fleet": [b.model.family for b in adaptive.bots],
            "incidents": sorted(INCIDENTS),
        },
    )
    return put(out / "summary.json", result)
