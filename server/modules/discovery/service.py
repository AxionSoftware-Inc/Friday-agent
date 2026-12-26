"""Durable source identity tracking for recurring, multi-source searches."""

import hashlib
import re
import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import db

_TRACKING_PARAMS = {'fbclid', 'gclid', 'ref', 'referrer', 'source', 'utm_campaign', 'utm_medium', 'utm_source'}


def _canonical_url(url: str) -> str:
    raw = str(url or '').strip()
    if not raw:
        return ''
    try:
        parsed = urlsplit(raw)
        if parsed.scheme not in {'http', 'https'} or not parsed.netloc:
            return raw.lower()
        query = urlencode(
            [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
             if key.lower() not in _TRACKING_PARAMS],
            doseq=True,
        )
        return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip('/') or '/', query, ''))
    except ValueError:
        return raw.lower()


def _source_key(source: dict) -> str:
    url = _canonical_url(source.get('url', ''))
    title = re.sub(r'\s+', ' ', str(source.get('title', '')).strip()).lower()
    raw = url or title
    return hashlib.sha256(raw.encode('utf-8')).hexdigest() if raw else ''


def unseen_sources(task_id: int, sources: list[dict]) -> list[dict]:
    clean = []
    keys = []
    for source in sources or []:
        url = _canonical_url(source.get('url', ''))
        if not url:
            continue
        key = _source_key({**source, 'url': url})
        clean.append({**source, 'url': url})
        keys.append(key)
    if not keys:
        return []
    with db.db() as connection:
        rows = connection.execute(
            f"SELECT source_key,content_hash FROM task_sources WHERE task_id=? AND source_key IN ({','.join('?' for _ in keys)})",
            (task_id, *keys),
        ).fetchall()
    known = {row['source_key']: row['content_hash'] for row in rows}
    return [
        source for source in clean
        if _source_key(source) not in known
        or (source.get('content_hash') and source.get('content_hash') != known[_source_key(source)])
    ]


def remember_sources(task_id: int, sources: list[dict]) -> None:
    now = time.time()
    with db.db() as connection:
        for source in sources or []:
            url = _canonical_url(source.get('url', ''))
            if not url:
                continue
            title = re.sub(r'\s+', ' ', str(source.get('title', '')).strip())[:500]
            content_hash = str(source.get('content_hash', '')).strip()[:128]
            key = _source_key({'title': title, 'url': url})
            connection.execute(
                'INSERT INTO task_sources(task_id,source_key,title,url,content_hash,first_seen,last_seen,seen_count) '
                'VALUES(?,?,?,?,?,?,?,1) ON CONFLICT(task_id,source_key) DO UPDATE SET '
                'title=excluded.title,url=excluded.url,content_hash=excluded.content_hash,last_seen=excluded.last_seen,'
                'seen_count=task_sources.seen_count+1',
                (task_id, key, title, url, content_hash, now, now),
            )


def append_seen_context(task_id: int, context: str, limit: int = 120) -> str:
    with db.db() as connection:
        rows = connection.execute(
            'SELECT title,url FROM task_sources WHERE task_id=? ORDER BY last_seen DESC LIMIT ?',
            (task_id, limit),
        ).fetchall()
    if not rows:
        return context
    known = '\n'.join(f"- {row['title'] or 'Eʼlon'}: {row['url']}" for row in rows)
    instruction = (
        '\nOldin ko‘rib chiqilgan eʼlonlar (ularni qayta tahlil qilmang, faqat yangi yoki '
        'mazmuni o‘zgargan bo‘lsa qaytaring):\n' + known
    )
    return (context + instruction)[:8000]
