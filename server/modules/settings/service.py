"""Runtime settings that can be changed without restarting the server."""

import time

import config
import db

_DEFAULTS = {
    'max_pages': config.CRAWL_MAX_PAGES,
    'max_depth': config.CRAWL_MAX_DEPTH,
    'max_bytes': config.CRAWL_MAX_BYTES,
    'links_per_page': config.CRAWL_LINKS_PER_PAGE,
    'recheck_hours': max(1, config.CRAWL_RECHECK_SECONDS // 3600),
    'timeout_seconds': config.CRAWL_TIMEOUT_SECONDS,
    'browser_enabled': int(config.CRAWL_BROWSER_ENABLED),
    'browser_wait_ms': config.CRAWL_BROWSER_WAIT_MS,
    'discovery_recheck_hours': config.DISCOVERY_RECHECK_HOURS,
}

_TOKEN_DEFAULTS = {
    'daily_budget': config.TOKEN_DAILY_BUDGET,
    'monthly_budget': config.TOKEN_MONTHLY_BUDGET,
    'max_output': config.TOKEN_MAX_OUTPUT,
}

_LIMITS = {
    'max_pages': (1, 500),
    'max_depth': (0, 3),
    'max_bytes': (262_144, 5_242_880),
    'links_per_page': (1, 50),
    'recheck_hours': (1, 168),
    'timeout_seconds': (5, 60),
    'browser_enabled': (0, 1),
    'browser_wait_ms': (0, 5000),
    'discovery_recheck_hours': (1, 168),
    'daily_budget': (1_000, 10_000_000),
    'monthly_budget': (10_000, 100_000_000),
    'max_output': (128, 16_384),
}


def get_crawler_settings() -> dict:
    values = dict(_DEFAULTS)
    with db.db() as connection:
        rows = connection.execute(
            "SELECT key,value FROM runtime_settings WHERE key LIKE 'crawler.%'"
        ).fetchall()
    for row in rows:
        key = row['key'].removeprefix('crawler.')
        if key not in values:
            continue
        try:
            values[key] = int(row['value'])
        except ValueError:
            continue
    return values


def update_crawler_settings(payload: dict) -> dict:
    current = get_crawler_settings()
    now = time.time()
    with db.db() as connection:
        for key, raw in payload.items():
            if key not in _LIMITS:
                continue
            try:
                value = int(raw)
            except (TypeError, ValueError) as error:
                raise ValueError(f'{key} son bo‘lishi kerak') from error
            low, high = _LIMITS[key]
            if not low <= value <= high:
                raise ValueError(f'{key} {low}–{high} oralig‘ida bo‘lishi kerak')
            connection.execute(
                'INSERT INTO runtime_settings(key,value,updated) VALUES(?,?,?) '
                'ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated=excluded.updated',
                (f'crawler.{key}', str(value), now),
            )
            current[key] = value
    return current


def _read(prefix: str, defaults: dict) -> dict:
    values = dict(defaults)
    with db.db() as connection:
        rows = connection.execute(
            'SELECT key,value FROM runtime_settings WHERE key LIKE ?', (prefix + '%',)
        ).fetchall()
    for row in rows:
        key = row['key'].removeprefix(prefix)
        if key not in values:
            continue
        try:
            values[key] = int(row['value'])
        except ValueError:
            continue
    return values


def get_token_settings() -> dict:
    return _read('token.', _TOKEN_DEFAULTS)


def update_token_settings(payload: dict) -> dict:
    current = get_token_settings()
    now = time.time()
    with db.db() as connection:
        for key, raw in payload.items():
            if key not in _TOKEN_DEFAULTS:
                continue
            try:
                value = int(raw)
            except (TypeError, ValueError) as error:
                raise ValueError(f'{key} son bo‘lishi kerak') from error
            low, high = _LIMITS[key]
            if not low <= value <= high:
                raise ValueError(f'{key} {low}–{high} oralig‘ida bo‘lishi kerak')
            connection.execute(
                'INSERT INTO runtime_settings(key,value,updated) VALUES(?,?,?) '
                'ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated=excluded.updated',
                (f'token.{key}', str(value), now),
            )
            current[key] = value
    return current
