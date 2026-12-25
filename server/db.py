import sqlite3
from contextlib import contextmanager

import config


@contextmanager
def db():
    connection = sqlite3.connect(config.DB, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON')
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY,
            owner TEXT NOT NULL,
            query TEXT NOT NULL,
            capability TEXT NOT NULL DEFAULT 'web_search',
            interval_hours INTEGER NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            next_run REAL NOT NULL,
            last_run REAL,
            error TEXT
        );
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY,
            task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            owner TEXT NOT NULL,
            summary TEXT NOT NULL,
            sources TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            created REAL NOT NULL,
            UNIQUE(task_id, fingerprint)
        );
        ''')
        cols = {row['name'] for row in c.execute('PRAGMA table_info(tasks)').fetchall()}
        if 'capability' not in cols:
            c.execute("ALTER TABLE tasks ADD COLUMN capability TEXT NOT NULL DEFAULT 'web_search'")
