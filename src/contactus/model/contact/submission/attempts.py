import json
import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from dataclasses import astuple
from hashlib import sha256
from pathlib import Path

from .enquiry import Enquiry


class SubmissionAttempts:
    """One connection per operation. Keep the existing Node SQLite keys and epoch milliseconds."""

    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        self._path = path
        self._clock = clock

    def initialise(self) -> None:
        with closing(sqlite3.connect(self._path)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS submission_attempts (
                    enquiry_hash TEXT PRIMARY KEY NOT NULL,
                    token_hash TEXT UNIQUE NOT NULL,
                    expires_at INTEGER NOT NULL
                ) STRICT;
                CREATE INDEX IF NOT EXISTS submission_attempts_expiry ON submission_attempts(expires_at);
            """)

    def claim(self, enquiry: Enquiry, token: str) -> bool:
        key = json.dumps(astuple(enquiry), ensure_ascii=False, separators=(",", ":"))
        with closing(sqlite3.connect(self._path, timeout=1)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            now = int(self._clock() * 1000)
            db.execute("DELETE FROM submission_attempts WHERE expires_at <= ?", (now,))
            result = db.execute(
                "INSERT INTO submission_attempts(enquiry_hash,token_hash,expires_at) VALUES(?,?,?) ON CONFLICT DO NOTHING",
                (self._digest(key), self._digest(token), now + 900_000),
            )
            return result.rowcount == 1

    def has_token(self, token: str) -> bool:
        # Replay detection only adds telemetry. Preserve the verification rejection on failure.
        try:
            with closing(sqlite3.connect(self._path, timeout=1)) as db:
                row = db.execute(
                    "SELECT 1 FROM submission_attempts WHERE token_hash=? AND expires_at>?",
                    (self._digest(token), int(self._clock() * 1000)),
                ).fetchone()
                return row is not None
        except sqlite3.Error:
            return False

    @staticmethod
    def _digest(value: str) -> str:
        return sha256(value.encode()).hexdigest()
