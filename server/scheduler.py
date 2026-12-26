import hashlib
import json
import logging
import threading
import time

import config
import db
from capabilities.base import CapabilityResult
from modules.cache import get_cached, put_cached
from modules.agent import resolve_capability
from modules.discovery import remember_sources, unseen_sources
from modules.memory import get_context
from modules.tools import execute
from modules.usage import estimate_tokens, record_usage
from modules.queue import build_task_queue

logger = logging.getLogger(__name__)
CLAIM_LOCK = threading.Lock()
RUNS = threading.BoundedSemaphore(max(1, config.MAX_CONCURRENT_RUNS))
TASK_QUEUE = None


def configure(container) -> None:
    global TASK_QUEUE
    TASK_QUEUE = container.task_queue


def _queue():
    global TASK_QUEUE
    if TASK_QUEUE is None:
        TASK_QUEUE = build_task_queue()
    return TASK_QUEUE


def _claim(task_id: int) -> tuple[dict, int] | None:
    now = time.time()
    with CLAIM_LOCK, db.db() as connection:
        task = connection.execute('SELECT * FROM tasks WHERE id=?', (task_id,)).fetchone()
        if not task or not task['active']:
            return None
        if task['lease_until'] is not None and task['lease_until'] > now:
            return None
        lease = now + max(60, config.TASK_LEASE_SECONDS)
        cursor = connection.execute(
            'UPDATE tasks SET lease_until=?,last_started=?,run_count=COALESCE(run_count,0)+1, '
            'next_run=? WHERE id=? AND active=1 AND (lease_until IS NULL OR lease_until<=?)',
            (lease, now, now + task['interval_hours'] * 3600, task_id, now),
        )
        if cursor.rowcount != 1:
            return None
        run = connection.execute(
            'INSERT INTO runs(task_id,owner,started,status) VALUES(?,?,?,?)',
            (task_id, task['owner'], now, 'running'),
        )
        return dict(task), int(run.lastrowid)


def _fingerprint(summary: str, sources: list[dict]) -> str:
    payload = {
        'summary': ' '.join(summary.split()).lower(),
        'urls': sorted(str(source.get('url', '')) for source in sources),
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def run_task(task_id: int) -> None:
    with RUNS:
        claimed = _claim(task_id)
        if not claimed:
            return
        task, run_id = claimed
        run_started_at = time.time()
        # The crawler's persistent page index now handles seen URLs. Do not inject a
        # long list of old links into every prompt; that only wastes input tokens.
        context = get_context(task['owner'])
        resolved = resolve_capability(task['query'], task['capability'])
        cache_hit = False
        try:
            cached = get_cached(task['owner'], resolved, task['query'])
            if cached:
                result = CapabilityResult(
                    summary=cached['summary'],
                    sources=cached['sources'],
                    structured=cached.get('structured', {}),
                )
                cache_hit = True
            else:
                result = execute(resolved, task['query'], context=context, owner=task['owner'], task_id=task_id)
                resolved = result.metadata.get('capability', resolved)
                put_cached(
                    task['owner'], resolved, task['query'], result.summary, result.sources,
                    max(60, config.CACHE_TTL_SECONDS), result.structured,
                )
            summary, sources, structured = result.summary, result.sources, result.structured
            fresh_sources = unseen_sources(task_id, sources)
            remember_sources(task_id, sources)
            fingerprint = _fingerprint(summary, sources)
            now = time.time()
            with db.db() as connection:
                previous = connection.execute(
                    'SELECT id,fingerprint,summary,sources,structured FROM results WHERE task_id=? ORDER BY id DESC LIMIT 1',
                    (task_id,),
                ).fetchone()
                # A recurring search may rediscover the same URLs. Keep the prior result
                # as the canonical fingerprint so unchanged listings do not create a new
                # notification or consume another result row.
                if previous:
                    if fresh_sources:
                        # Keep the notification focused on genuinely new listings;
                        # previously reviewed URLs remain in task_sources only.
                        sources = fresh_sources
                        fingerprint = _fingerprint(summary, sources)
                    else:
                        summary = previous['summary']
                        sources = json.loads(previous['sources'])
                        structured = json.loads(previous['structured'] or '{}')
                        fingerprint = previous['fingerprint']
                unchanged = bool(previous and previous['fingerprint'] == fingerprint)
                change_type = 'new' if not previous else ('unchanged' if unchanged else 'updated')
                cursor = connection.execute(
                    'INSERT OR IGNORE INTO results(task_id,owner,summary,sources,structured,fingerprint,change_type,created) VALUES(?,?,?,?,?,?,?,?)',
                    (task_id, task['owner'], summary, json.dumps(sources, ensure_ascii=False),
                     json.dumps(structured or {}, ensure_ascii=False), fingerprint, change_type, now),
                )
                result_id = cursor.lastrowid or None
                if result_id is None:
                    row = connection.execute(
                        'SELECT id FROM results WHERE task_id=? AND fingerprint=?', (task_id, fingerprint)
                    ).fetchone()
                    result_id = row['id'] if row else None
                connection.execute(
                    'UPDATE tasks SET last_run=?,error=NULL,failure_count=0,lease_until=NULL,next_run=? WHERE id=?',
                    (now, now + task['interval_hours'] * 3600, task_id),
                )
                measured_prompt = estimate_tokens(task['query'] + context)
                measured_output = estimate_tokens(summary)
                if result.metadata.get('usage_recorded'):
                    usage_row = connection.execute(
                        'SELECT COALESCE(SUM(prompt_tokens),0) AS prompt_tokens, '
                        'COALESCE(SUM(output_tokens),0) AS output_tokens FROM usage '
                        'WHERE task_id=? AND created>=?', (task_id, run_started_at),
                    ).fetchone()
                    measured_prompt = int(usage_row['prompt_tokens'] or 0)
                    measured_output = int(usage_row['output_tokens'] or 0)
                connection.execute(
                    'UPDATE runs SET finished=?,status=?,result_id=?,prompt_tokens=?,output_tokens=?,cache_hit=? WHERE id=?',
                    (now, 'unchanged' if unchanged else ('cached' if cache_hit else 'success'), result_id,
                     measured_prompt, measured_output, int(cache_hit), run_id),
                )
            if not result.metadata.get('usage_recorded'):
                record_usage(
                    task['owner'], 'task', task['query'] + context, summary,
                    task_id=task_id, cache_hit=cache_hit, used_search=not cache_hit,
                )
        except Exception as error:
            now = time.time()
            logger.warning('Task %s failed: %s', task_id, error)
            with db.db() as connection:
                row = connection.execute('SELECT failure_count FROM tasks WHERE id=?', (task_id,)).fetchone()
                failures = int(row['failure_count'] or 0) + 1 if row else 1
                delay = min(config.RETRY_MAX_SECONDS, config.RETRY_BASE_SECONDS * (2 ** min(failures - 1, 6)))
                connection.execute(
                    'UPDATE tasks SET last_run=?,error=?,last_error_at=?,failure_count=?,lease_until=NULL,next_run=? WHERE id=?',
                    (now, str(error)[:300], now, failures, now + delay, task_id),
                )
                connection.execute(
                    'UPDATE runs SET finished=?,status=?,error=? WHERE id=?',
                    (now, 'failed', str(error)[:300], run_id),
                )


def scheduler(stop_event):
    while not stop_event.is_set():
        try:
            now = time.time()
            with db.db() as connection:
                due = connection.execute(
                    'SELECT id FROM tasks WHERE active=1 AND next_run<=? '
                    'AND (lease_until IS NULL OR lease_until<=?) ORDER BY next_run LIMIT 50',
                    (now, now),
                ).fetchall()
            for row in due:
                if stop_event.is_set():
                    break
                if not submit_task(row['id']):
                    break
        except Exception:
            logger.exception('Scheduler loop error')
        stop_event.wait(max(1, config.SCHEDULER_INTERVAL))


def _queued_run(task_id: int) -> None:
    run_task(task_id)


def submit_task(task_id: int) -> bool:
    """Submit a task to the bounded worker queue without creating unbounded threads."""
    return _queue().submit(task_id, _queued_run)


def start_queue_consumer(stop_event) -> None:
    _queue().start_consumer(_queued_run, stop_event)
