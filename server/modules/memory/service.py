import time

import db
import config


def list_memory(owner: str) -> list[dict]:
    with db.db() as connection:
        rows = connection.execute(
            'SELECT id,kind,key,value,updated FROM memory WHERE owner=? ORDER BY updated DESC',
            (owner,),
        ).fetchall()
    return [dict(row) for row in rows]


def set_memory(owner: str, key: str, value: str, kind: str = 'preference') -> int:
    key, value, kind = key.strip(), value.strip(), kind.strip() or 'preference'
    if not key or not value or len(key) > 120 or len(value) > 2000:
        raise ValueError('Xotira kaliti va qiymati kerak')
    now = time.time()
    with db.db() as connection:
        connection.execute(
            'INSERT INTO memory(owner,kind,key,value,updated) VALUES(?,?,?,?,?) '
            'ON CONFLICT(owner,key) DO UPDATE SET kind=excluded.kind,value=excluded.value,updated=excluded.updated',
            (owner, kind, key, value, now),
        )
        row = connection.execute(
            'SELECT id FROM memory WHERE owner=? AND key=?', (owner, key)
        ).fetchone()
    return int(row['id'])


def delete_memory(owner: str, memory_id: int) -> bool:
    with db.db() as connection:
        cursor = connection.execute(
            'DELETE FROM memory WHERE id=? AND owner=?', (memory_id, owner)
        )
    return cursor.rowcount > 0


def get_context(owner: str) -> str:
    memories = list_memory(owner)
    context = '\n'.join(f"- {item['key']}: {item['value']}" for item in memories)
    return context[:config.MAX_MEMORY_CHARS]
