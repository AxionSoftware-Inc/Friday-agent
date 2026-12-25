import time

import db
from capabilities import get_capability


def list_tasks(owner: str) -> list[dict]:
    with db.db() as connection:
        rows = connection.execute(
            'SELECT id,query,capability,interval_hours,active,next_run,last_run,error,run_count,failure_count,last_started,lease_until '
            'FROM tasks WHERE owner=? ORDER BY id DESC',
            (owner,),
        ).fetchall()
    return [dict(row) for row in rows]


def create_task(owner: str, query: str, capability: str, interval_hours: int) -> int:
    query = query.strip()
    capability = capability.strip() or 'web_search'
    if not 3 <= len(query) <= 2000:
        raise ValueError('Topshiriq 3–2000 ta belgidan iborat bo‘lishi kerak')
    if interval_hours not in (12, 24):
        raise ValueError('Interval 12 yoki 24 soat bo‘lishi kerak')
    if capability != 'auto' and get_capability(capability) is None:
        raise ValueError('Noto‘g‘ri tool turi')
    with db.db() as connection:
        cursor = connection.execute(
            'INSERT INTO tasks(owner,query,capability,interval_hours,next_run) VALUES(?,?,?,?,?)',
            (owner, query, capability, interval_hours, time.time()),
        )
        return int(cursor.lastrowid)


def delete_task(owner: str, task_id: int) -> bool:
    with db.db() as connection:
        cursor = connection.execute(
            'DELETE FROM tasks WHERE id=? AND owner=?', (task_id, owner)
        )
    return cursor.rowcount > 0


def task_action(owner: str, task_id: int, action: str) -> tuple[bool, str]:
    if action not in ('pause', 'resume', 'run'):
        return False, 'Noto‘g‘ri task amali'
    with db.db() as connection:
        task = connection.execute(
            'SELECT active FROM tasks WHERE id=? AND owner=?', (task_id, owner)
        ).fetchone()
        if not task:
            return False, 'Topilmadi'
        if action == 'run' and not task['active']:
            return False, 'Avval taskni yoqing'
        if action == 'pause':
            connection.execute('UPDATE tasks SET active=0 WHERE id=?', (task_id,))
        else:
            connection.execute(
                'UPDATE tasks SET active=1,next_run=? WHERE id=?',
                (time.time(), task_id),
            )
    return True, ''
