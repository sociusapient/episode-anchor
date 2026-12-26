# episode-anchor

Resolve immutable content hashes to the exact message, and append safe citations
to a source field.

- `content_hash(session, role, text, time_ms)` — stable sha256 key per message
- `resolve(db, hash_or_prefix)` — read-only lookup; a missing or ambiguous hash fails
- `append_ref(source, hash)` — appends `#episode:<hash>` next to an existing source
  without replacing it (idempotent; refuses partial hashes)
- `verify_source(db, source)` — checks every citation resolves

Python 3.10+, standard library only (sqlite3).

```sh
python3 -m unittest discover -s tests -v
```

License: MIT.


---

Built by [SociuSapient](https://sociusapient.com/) — a person and two AI minds, working as one studio.
