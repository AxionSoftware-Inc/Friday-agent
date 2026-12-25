import hashlib
import json
import logging
import threading
import time

import config
import db
from capabilities import get_capability

logger = logging.getLogger(__name__)
LOCK = threading.Lock()


def run_task(task_id):
    with LOCK:
        with db.db() as c:
            task = c.execute('SELECT * FROM tasks WHERE id=? AND active=1', (task_id,)).fetchone()
            if not task:
                return
            # Claim before making the network call so concurrent triggers cannot overlap.
            c.execute('UPDATE tasks SET next_run=? WHERE id=?', (time.time() + task['interval_hours'] * 3600, task_id))
    try:
        cap = get_capability(task['capability']) or get_capability('web_search')
        result = cap.run(task['query'])
        summary, sources = result.summary, result.sources
        fingerprint = hashlib.sha256('\n'.join(sorted(s['url'] for s in sources)).encode()).hexdigest()
        with db.db() as c:
            c.execute(
                'INSERT OR IGNORE INTO results(task_id,owner,summary,sources,fingerprint,created) VALUES(?,?,?,?,?,?)',
                (task_id, task['owner'], summary, json.dumps(sources, ensure_ascii=False), fingerprint, time.time()),
            )
            c.execute('UPDATE tasks SET last_run=?,error=NULL WHERE id=?', (time.time(), task_id))
    except Exception as e:
        logger.warning('Task %s failed: %s', task_id, e)
        with db.db() as c:
            c.execute(
                'UPDATE tasks SET last_run=?,error=?,next_run=? WHERE id=?',
                (time.time(), str(e)[:300], time.time() + 3600, task_id),
            )


def scheduler(stop_event):
    while not stop_event.is_set():
        try:
            with db.db() as c:
                due = c.execute(
                    'SELECT id FROM tasks WHERE active=1 AND next_run<=? ORDER BY next_run',
                    (time.time(),),
                ).fetchall()
            for row in due:
                if stop_event.is_set():
                    break
                run_task(row['id'])
        except Exception:
            logger.exception('Scheduler loop error')
        stop_event.wait(config.SCHEDULER_INTERVAL)
