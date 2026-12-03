"""Small transactional document store; media stays on the local filesystem."""
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4

from .config import DATA

LOCK = threading.RLock()


def now():
    return datetime.now(timezone.utc).isoformat()


def uid():
    return uuid4().hex


@contextmanager
def connect():
    db = sqlite3.connect(DATA / 'studio.sqlite3', timeout=30)
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('CREATE TABLE IF NOT EXISTS documents (kind TEXT, id TEXT, body TEXT NOT NULL, PRIMARY KEY(kind,id))')
    try:
        with db:
            yield db
    finally:
        db.close()


def put(kind, item):
    with LOCK, connect() as db:
        db.execute('INSERT OR REPLACE INTO documents VALUES (?,?,?)', (kind, item['id'], json.dumps(item)))
    return item


def get(kind, identifier):
    with connect() as db:
        row = db.execute('SELECT body FROM documents WHERE kind=? AND id=?', (kind, identifier)).fetchone()
    return json.loads(row[0]) if row else None


def all_items(kind):
    with connect() as db:
        rows = db.execute('SELECT body FROM documents WHERE kind=? ORDER BY rowid DESC', (kind,)).fetchall()
    return [json.loads(r[0]) for r in rows]


def patch(kind, identifier, **updates):
    with LOCK:
        item = get(kind, identifier)
        if item is None:
            raise KeyError(identifier)
        item.update(updates)
        return put(kind, item)


def delete(kind, identifier):
    with LOCK, connect() as db:
        db.execute('DELETE FROM documents WHERE kind=? AND id=?', (kind, identifier))
