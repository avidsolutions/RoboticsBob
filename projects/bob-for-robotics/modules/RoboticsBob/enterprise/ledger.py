"""Atomic outbox, hash-linked trace and deduplicated local enterprise projections."""

from __future__ import annotations

import math
import re
import sqlite3
from pathlib import Path

from partner import parse
from rb.common import canonical, require, sha

GENESIS = "0" * 64
SINKS = ("EAM", "ERP", "MES", "WMS", "INVENTORY", "ORCHESTRATE")
SECRET = re.compile(
    r"(?:^|_)(password|passwd|authorization|api_?key|token|cookie|secret|private_?key)(?:$|_)",
    re.IGNORECASE,
)


def safe(value, depth=0):
    require(depth <= 14, "event nesting limit")
    if isinstance(value, dict):
        for k, v in value.items():
            require(
                type(k) == str and len(k) <= 128 and not SECRET.search(k),
                "sensitive event field",
            )
            safe(v, depth + 1)
    elif isinstance(value, list):
        for v in value:
            safe(v, depth + 1)
    elif isinstance(value, str):
        require(
            len(value) <= 4096
            and not re.search(
                r"(?i)bearer\s|-----BEGIN .*PRIVATE KEY|(?:password|api_key)\s*=", value
            ),
            "sensitive or oversized content",
        )

    else:
        require(
            value is None
            or type(value) in (bool, int)
            or (type(value) == float and math.isfinite(value)),
            "use JSON event data",
        )


def event(source, sequence, row):
    require(
        type(row) == dict
        and {"actor", "kind", "subject", "data"} <= row.keys()
        and type(row["data"]) == dict,
        "missing trace data",
    )
    require(
        all(
            type(row[k]) == str and 0 < len(row[k]) <= 160 and row[k].isprintable()
            for k in ("kind", "subject", "actor")
        ),
        "invalid event label",
    )
    require(
        re.fullmatch(r"[a-z][a-z0-9-]{1,32}", source)
        and type(sequence) == int
        and sequence >= 0,
        "invalid stream",
    )
    safe(row)
    require(len(canonical(row)) <= 65536, "large event")
    # Identity is independent of body so a different replay of a key conflicts.
    return {
        "specversion": "1.0",
        "id": sha(canonical([source, sequence])),
        "source": "urn:roboticsbob:simulation:" + source,
        "subject": row["subject"],
        "type": "org.roboticsbob." + source + ".observation",
        "datacontenttype": "application/json",
        "data": row,
    }


class Journal:
    """SQLite in a trusted private directory. Receiver dedup is durable across restarts."""

    def __init__(self, path: Path):
        require(
            not path.is_symlink() and (not path.exists() or path.is_file()),
            "use a regular local DB",
        )
        self.db = sqlite3.connect(path, timeout=10)
        self.db.execute("PRAGMA trusted_schema=OFF")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, data BLOB NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS outbox(id TEXT NOT NULL REFERENCES events(id), sink TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(id,sink));
        CREATE TABLE IF NOT EXISTS receipts(sink TEXT NOT NULL, id TEXT NOT NULL REFERENCES events(id), digest TEXT NOT NULL, PRIMARY KEY(sink,id));
        """)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()

    def ingest(self, source, rows, sinks):
        require(
            0 < len(sinks) == len(set(sinks)) and set(sinks) <= set(SINKS),
            "unsupported system",
        )
        total = 0
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            tip = db.execute(
                "SELECT seq,hash FROM events ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            seq, prev = tip or (0, GENESIS)
            for index, row in enumerate(rows):
                item = event(source, index, row)
                raw = canonical(item)
                key = item["id"]
                old = db.execute(
                    "SELECT data FROM events WHERE id=?", (key,)
                ).fetchone()
                if old:
                    require(
                        old[0] == raw
                        and set(sinks)
                        == {
                            x[0]
                            for x in db.execute(
                                "SELECT sink FROM outbox WHERE id=?", (key,)
                            )
                        },
                        "idempotency conflict",
                    )
                    continue
                seq += 1
                link = sha(prev.encode() + raw + canonical(sorted(sinks)))
                db.execute(
                    "INSERT INTO events VALUES (?,?,?,?,?)", (seq, key, raw, prev, link)
                )
                db.executemany(
                    "INSERT INTO outbox(id,sink) VALUES(?,?)", [(key, s) for s in sinks]
                )
                prev = link
                total += 1
        return total

    def flush(self, lose_first=False):
        # Simulate a downstream commit with one lost acknowledgment. A retry
        # compares the original bytes at the receiver before marking it sent.
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            self.inspect()
            records = db.execute(
                "SELECT o.id,o.sink,e.data FROM outbox o JOIN events e USING(id) WHERE sent=0 ORDER BY e.seq,o.sink"
            ).fetchall()
            for n, (key, sink, payload) in enumerate(records):
                digest = sha(payload)
                db.execute(
                    "INSERT OR IGNORE INTO receipts VALUES(?,?,?)", (sink, key, digest)
                )
                require(
                    db.execute(
                        "SELECT digest FROM receipts WHERE sink=? AND id=?", (sink, key)
                    ).fetchone()
                    == (digest,),
                    "receipt conflicts with outbox",
                )
                db.execute(
                    "UPDATE outbox SET attempts=attempts+1,sent=? WHERE sink=? AND id=?",
                    (int(not (lose_first and n == 0)), sink, key),
                )
        return len(records)

    def inspect(self, head=None):
        previous = GENESIS
        count = 0
        for seq, key, raw, prev, link in self.db.execute(
            "SELECT * FROM events ORDER BY seq"
        ):
            targets = [
                r[0]
                for r in self.db.execute(
                    "SELECT sink FROM outbox WHERE id=? ORDER BY sink", (key,)
                )
            ]
            count += 1
            require(
                seq == count
                and targets
                and set(targets) <= set(SINKS)
                and prev == previous
                and parse(raw)["id"] == key
                and sha(prev.encode() + raw + canonical(targets)) == link,
                "broken event chain",
            )
            previous = link
        if head is not None:
            require(head == previous, "unexpected chain tip")
        require(
            not self.db.execute(
                "SELECT 1 FROM outbox WHERE sent NOT IN (0,1) OR typeof(attempts)!='integer' OR attempts<sent LIMIT 1"
            ).fetchone(),
            "invalid outbox state",
        )
        require(
            not self.db.execute(
                "SELECT 1 FROM receipts r LEFT JOIN outbox o ON r.id=o.id AND r.sink=o.sink WHERE o.id IS NULL LIMIT 1"
            ).fetchone(),
            "unexpected receipt",
        )
        pending = self.db.execute(
            "SELECT count(*) FROM outbox WHERE sent=0"
        ).fetchone()[0]
        delivered = 0
        for raw, digest, sent in self.db.execute(
            "SELECT e.data,r.digest,o.sent FROM events e JOIN outbox o ON e.id=o.id LEFT JOIN receipts r ON r.id=o.id AND r.sink=o.sink"
        ):
            require(
                (digest is None and not sent) or digest == sha(raw), "invalid receipt"
            )
            delivered += sent
        require(
            self.db.execute("PRAGMA foreign_key_check").fetchone() is None,
            "orphaned event",
        )
        return {
            "event_count": count,
            "tip": previous,
            "pending": pending,
            "confirmed": delivered,
            "destinations": dict(
                self.db.execute("SELECT sink,count(*) FROM receipts GROUP BY sink")
            ),
        }

    def export(self, path):
        with path.open("xb") as stream:
            for raw, prev, digest in self.db.execute(
                "SELECT data,prev,hash FROM events ORDER BY seq"
            ):
                stream.write(raw + b"\n")


def publish(out: Path, streams: dict):
    """No outbound network path. Receiver tables model durable broker handoff."""
    db_path = out / "journal.sqlite3"
    with Journal(db_path) as db:
        for source, (rows, sinks) in streams.items():
            require(
                len(rows) > 0 and db.ingest(source, rows, sinks) == len(rows),
                "incomplete trace",
            )
            require(db.ingest(source, rows, sinks) == 0, "duplicate delivery")
        db.flush(lose_first=True)
        require(db.inspect()["pending"] == 1, "dropped reply was not observed")
    with Journal(db_path) as db:
        require(db.flush() == 1 and db.flush() == 0, "retry did not converge")
        result = db.inspect()
        require(result["pending"] == 0, "unresolved acknowledgments")
        db.export(out / "events.ndjson")
    result.update(
        lost_reply_recovered=True,
        scope="local transactional event projections, no enterprise network writes",
    )
    return result
