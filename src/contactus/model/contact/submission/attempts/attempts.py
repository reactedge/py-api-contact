import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

from ..enquiry import Enquiry
from .key import AttemptKey


class SubmissionAttempts:
    """One connection per operation. Keep the existing Node SQLite keys and epoch milliseconds."""

    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        self._database_path = path
        self._clock = clock

    def initialise(self) -> None:
        with closing(sqlite3.connect(self._database_path)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS submission_attempts (
                    enquiry_hash TEXT PRIMARY KEY NOT NULL,
                    token_hash TEXT UNIQUE NOT NULL,
                    expires_at INTEGER NOT NULL
                ) STRICT;
                CREATE INDEX IF NOT EXISTS submission_attempts_expiry ON submission_attempts(expires_at);
            """)

    def claim(self, enquiry: Enquiry, token: str) -> bool:
        enquiry_hash = AttemptKey.enquiry(enquiry)
        token_hash = AttemptKey.digest(token)
        with closing(sqlite3.connect(self._database_path, timeout=1)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            now_ms = int(self._clock() * 1000)
            db.execute("DELETE FROM submission_attempts WHERE expires_at <= ?", (now_ms,))
            insert_cursor = db.execute(
                "INSERT INTO submission_attempts(enquiry_hash,token_hash,expires_at) VALUES(?,?,?) ON CONFLICT DO NOTHING",
                (enquiry_hash, token_hash, now_ms + 900_000),
            )
            return insert_cursor.rowcount == 1

    def has_token(self, token: str) -> bool:
        # Replay detection only adds telemetry. Preserve the verification rejection on failure.
        try:
            with closing(sqlite3.connect(self._database_path, timeout=1)) as db:
                row = db.execute(
                    "SELECT 1 FROM submission_attempts WHERE token_hash=? AND expires_at>?",
                    (AttemptKey.digest(token), int(self._clock() * 1000)),
                ).fetchone()
                return row is not None
        except sqlite3.Error:
            return False
