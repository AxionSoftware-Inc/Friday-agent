import json
import time

import config
import db


def cached_seeds(task_id: int, limit: int = 80) -> list[dict]:
    with db.db() as connection:
        rows = connection.execute(
            'SELECT title,url FROM crawl_pages WHERE task_id=? ORDER BY fetched_at DESC LIMIT ?',
            (task_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def discovery_state(task_id: int) -> tuple[list[dict], float | None]:
    with db.db() as connection:
        row = connection.execute(
            'SELECT seeds,last_discovered FROM task_discovery WHERE task_id=?', (task_id,)
        ).fetchone()
    if not row:
        return [], None
    return json.loads(row['seeds'] or '[]'), float(row['last_discovered'])


def save_discovery(task_id: int, seeds: list[dict]) -> None:
    with db.db() as connection:
        connection.execute(
            'INSERT INTO task_discovery(task_id,seeds,last_discovered) VALUES(?,?,?) '
            'ON CONFLICT(task_id) DO UPDATE SET seeds=excluded.seeds,last_discovered=excluded.last_discovered',
            (task_id, json.dumps(seeds, ensure_ascii=False), time.time()),
        )


def discovery_due(task_id: int, interval_hours: int | None = None) -> bool:
    _, last = discovery_state(task_id)
    if last is None:
        return True
    hours = interval_hours or config.DISCOVERY_RECHECK_HOURS
    return time.time() - last >= max(1, hours) * 3600
