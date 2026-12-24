#!/usr/bin/env python3
"""Resolve immutable episode hashes to the exact message, and cite them safely.

An "episode" is one ingested message. Its content hash is the sha256 of
session, role, text and timestamp, so the same message always has the same key.
A citation is the token `#episode:<hash>` appended to a plain source field.
"""
import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone

REF_RE = re.compile(r"#episode:([0-9a-fA-F]{8,64})")
HEX_RE = re.compile(r"^[0-9a-fA-F]{8,64}$")


class EpisodeError(LookupError):
    """A hash or prefix that does not identify exactly one episode."""


def content_hash(session, role, text, time_ms):
    """Stable sha256 key for one message: session / role / text / time."""
    payload = json.dumps([session, role, text, int(time_ms)], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def init_store(path):
    db = sqlite3.connect(path)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS message (
            id TEXT PRIMARY KEY, session_id TEXT, time_created INTEGER, data TEXT
        );
        CREATE TABLE IF NOT EXISTS part (
            id TEXT PRIMARY KEY, message_id TEXT, data TEXT
        );
        CREATE TABLE IF NOT EXISTS ledger (
            hash TEXT PRIMARY KEY, session_id TEXT, message_id TEXT
        );
        """
    )
    db.commit()
    return db


def add_episode(db, session, message_id, role, text, time_ms):
    """Ingest one message and return its content hash (idempotent)."""
    h = content_hash(session, role, text, time_ms)
    db.execute(
        "INSERT OR IGNORE INTO message VALUES (?,?,?,?)",
        (message_id, session, int(time_ms), json.dumps({"role": role})),
    )
    db.execute(
        "INSERT OR IGNORE INTO part VALUES (?,?,?)",
        (message_id + ":0", message_id, json.dumps({"text": text})),
    )
    db.execute("INSERT OR IGNORE INTO ledger VALUES (?,?,?)", (h, session, message_id))
    db.commit()
    return h


def resolve(db, prefix):
    """Return one episode for a full hash or a unique >=8-hex prefix."""
    h = (prefix or "").strip().lower()
    if not HEX_RE.match(h):
        raise ValueError("not an episode hash (need 8-64 hex chars)")
    if len(h) == 64:
        rows = db.execute(
            "SELECT hash, session_id, message_id FROM ledger WHERE hash=?", (h,)
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT hash, session_id, message_id FROM ledger WHERE hash LIKE ? LIMIT 5",
            (h + "%",),
        ).fetchall()
    if not rows:
        raise EpisodeError("no episode hash matches %s" % h)
    if len(rows) > 1:
        raise EpisodeError("ambiguous prefix %s" % h)
    row = rows[0]
    msg = db.execute(
        "SELECT data, time_created FROM message WHERE id=?", (row[2],)
    ).fetchone()
    part = db.execute(
        "SELECT data FROM part WHERE message_id=? LIMIT 1", (row[2],)
    ).fetchone()
    role = json.loads(msg[0]).get("role", "") if msg else ""
    text = json.loads(part[0]).get("text", "") if part else ""
    ts = msg[1] if msg else None
    when = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).isoformat() if ts else ""
    return {
        "hash": row[0], "session": row[1], "message": row[2],
        "role": role, "time": when, "text": text,
    }


def append_ref(source, full_hash):
    """Append `#episode:<hash>` beside an existing source; never replace it."""
    h = (full_hash or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", h):
        raise ValueError("refusing a non-full episode hash")
    base = (source or "").strip()
    if "#episode:" in base:
        return base
    if not base:
        return "#episode:" + h
    if base.startswith("session:") and " " not in base and "#" not in base:
        return base + "#episode:" + h
    return base + " #episode:" + h


def refs(source):
    return REF_RE.findall(source or "")


def verify_source(db, source):
    """Return [(hash, ok, detail)] for every citation in a source string."""
    out = []
    for h in refs(source):
        try:
            ep = resolve(db, h)
            out.append((h, True, ep["session"] + " " + ep["message"]))
        except (ValueError, EpisodeError) as exc:
            out.append((h, False, str(exc)))
    return out


def main(argv):
    if len(argv) != 3 or argv[1] != "resolve":
        print("usage: episode_anchor.py resolve <hash> [db]")
        return 2
    db = init_store(argv[2] if len(argv) > 3 else "episodes.db")
    try:
        ep = resolve(db, argv[2])
    except (ValueError, EpisodeError) as exc:
        print("episode: %s" % exc)
        return 1
    print("%s  %s  %s  %s" % (ep["hash"][:12], ep["session"], ep["role"], ep["time"]))
    print(ep["text"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
