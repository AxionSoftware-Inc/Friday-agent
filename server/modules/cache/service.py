import hashlib
import json
import time

import db


def _key(owner: str, capability: str, query: str) -> str:
    raw = f'{owner}\n{capability.strip().lower()}\n{query.strip().lower()}'.encode()
    return hashlib.sha256(raw).hexdigest()


def get_cached(owner: str, capability: str, query: str) -> dict | None:
    key = _key(owner, capability, query)
    with db.db() as connection:
        row = connection.execute(
            'SELECT summary,sources,structured,created,expires FROM search_cache WHERE owner=? AND cache_key=? AND expires>? ',
            (owner, key, time.time()),
        ).fetchone()
    if not row:
        return None
    return {
        'summary': row['summary'],
        'sources': json.loads(row['sources']),
        'structured': json.loads(row['structured'] or '{}'),
        'created': row['created'],
    }


def put_cached(owner: str, capability: str, query: str, summary: str, sources: list[dict], ttl: int, structured: dict | None = None) -> None:
    now = time.time()
    with db.db() as connection:
        connection.execute(
            'INSERT INTO search_cache(cache_key,owner,capability,query,summary,sources,structured,created,expires) '
            'VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(cache_key) DO UPDATE SET summary=excluded.summary, '
            'sources=excluded.sources,structured=excluded.structured,created=excluded.created,expires=excluded.expires',
            (_key(owner, capability, query), owner, capability, query, summary,
             json.dumps(sources, ensure_ascii=False), json.dumps(structured or {}, ensure_ascii=False), now, now + ttl),
        )
