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
            change_type TEXT NOT NULL DEFAULT 'new',
            created REAL NOT NULL,
            UNIQUE(task_id, fingerprint)
        );
        CREATE TABLE IF NOT EXISTS memory (
            id INTEGER PRIMARY KEY,
            owner TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'preference',
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            updated REAL NOT NULL,
            UNIQUE(owner, key)
        );
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY,
            task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            owner TEXT NOT NULL,
            started REAL NOT NULL,
            finished REAL,
            status TEXT NOT NULL,
            error TEXT,
            result_id INTEGER,
            prompt_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            cache_hit INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS usage (
            id INTEGER PRIMARY KEY,
            owner TEXT NOT NULL,
            operation TEXT NOT NULL,
            task_id INTEGER,
            created REAL NOT NULL,
            prompt_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            total_tokens INTEGER NOT NULL DEFAULT 0,
            cache_hit INTEGER NOT NULL DEFAULT 0,
            used_search INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS search_cache (
            cache_key TEXT PRIMARY KEY,
            owner TEXT NOT NULL,
            capability TEXT NOT NULL,
            query TEXT NOT NULL,
            summary TEXT NOT NULL,
            sources TEXT NOT NULL,
            created REAL NOT NULL,
            expires REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS task_sources (
            id INTEGER PRIMARY KEY,
            task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            source_key TEXT NOT NULL,
            title TEXT NOT NULL DEFAULT '',
            url TEXT NOT NULL,
            first_seen REAL NOT NULL,
            last_seen REAL NOT NULL,
            seen_count INTEGER NOT NULL DEFAULT 1,
            UNIQUE(task_id, source_key)
        );
        ''')
        cols = {row['name'] for row in c.execute('PRAGMA table_info(tasks)').fetchall()}
        if 'capability' not in cols:
            c.execute("ALTER TABLE tasks ADD COLUMN capability TEXT NOT NULL DEFAULT 'web_search'")
        for name, definition in (
            ('run_count', 'INTEGER NOT NULL DEFAULT 0'),
            ('failure_count', 'INTEGER NOT NULL DEFAULT 0'),
            ('last_started', 'REAL'),
            ('last_error_at', 'REAL'),
            ('lease_until', 'REAL'),
        ):
            if name not in cols:
                c.execute(f'ALTER TABLE tasks ADD COLUMN {name} {definition}')
        result_cols = {row['name'] for row in c.execute('PRAGMA table_info(results)').fetchall()}
        if 'change_type' not in result_cols:
            c.execute("ALTER TABLE results ADD COLUMN change_type TEXT NOT NULL DEFAULT 'new'")
