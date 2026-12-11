"""Local durable state. Business commands share a single transaction."""

import json
import sqlite3
from contextlib import contextmanager

from keybench.values import Problem, canonical


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None, timeout=4)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS bench_state (
                kind TEXT NOT NULL,
                identifier TEXT NOT NULL,
                scope TEXT NOT NULL,
                payload TEXT NOT NULL,
                PRIMARY KEY (kind, identifier)
            ) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS by_scope ON bench_state(kind, scope, identifier);
        """)

    def close(self):
        self.db.close()

    @contextmanager
    def command(self, write):
        self.db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield
        except BaseException:
            self.db.rollback()
            raise
        else:
            self.db.commit()

    def find(self, kind, identifier):
        row = self.db.execute(
            "SELECT payload FROM bench_state WHERE kind = ? AND identifier = ?",
            (kind, identifier),
        ).fetchone()
        return None if row is None else json.loads(row[0])

    def require(self, kind, identifier, label):
        value = self.find(kind, identifier)
        if value is None:
            raise Problem(f"{label} {identifier} not found", 404)
        return value

    def insert(self, kind, identifier, scope, payload):
        try:
            self.db.execute(
                "INSERT INTO bench_state VALUES (?, ?, ?, ?)",
                (kind, identifier, scope, canonical(payload)),
            )
        except sqlite3.IntegrityError as error:
            raise Problem(f"{kind} {identifier} already exists", 409) from error

    def replace(self, kind, identifier, payload):
        cursor = self.db.execute(
            "UPDATE bench_state SET payload = ? WHERE kind = ? AND identifier = ?",
            (canonical(payload), kind, identifier),
        )
        if cursor.rowcount != 1:
            raise Problem(f"{kind} {identifier} not found", 404)

    def in_scope(self, kind, scope):
        query = self.db.execute(
            "SELECT payload FROM bench_state WHERE kind = ? AND scope = ? ORDER BY identifier",
            (kind, scope),
        )
        return [json.loads(row[0]) for row in query]
