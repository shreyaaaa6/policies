"""SQLite persistence for verified Ripple claims."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from pathlib import Path

from ripple.schema import Claim


class ClaimStore:
    """Stores and queries verified Claim objects in a SQLite database."""

    def __init__(self, db_path: Path | str = "ripple.db") -> None:
        self.db_path = Path(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS claims (
                    id TEXT PRIMARY KEY,
                    subject TEXT NOT NULL,
                    attribute TEXT NOT NULL,
                    value TEXT NOT NULL,
                    unit TEXT NOT NULL DEFAULT '',
                    scope TEXT NOT NULL DEFAULT 'all',
                    conditions TEXT NOT NULL DEFAULT '',
                    file TEXT NOT NULL,
                    line INTEGER NOT NULL,
                    quote TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_claims_file ON claims(file)")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_claims_subject ON claims(subject, attribute)"
            )

    def save_claims(self, claims: Sequence[Claim]) -> int:
        """Upsert a sequence of claims and return the number written."""
        rows = [
            (
                c.id,
                c.subject,
                c.attribute,
                c.value,
                c.unit,
                c.scope,
                c.conditions,
                c.file,
                c.line,
                c.quote,
            )
            for c in claims
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO claims
                    (id, subject, attribute, value, unit, scope, conditions, file, line, quote)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

    def list_claims(self, file: str | None = None) -> list[Claim]:
        """Return all stored claims, optionally filtered by relative file path."""
        query = (
            "SELECT id, subject, attribute, value, unit, scope, conditions, file, line, quote "
            "FROM claims"
        )
        params: tuple[str, ...] = ()
        if file is not None:
            query += " WHERE file = ?"
            params = (file,)
        query += " ORDER BY file, line, id"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()

        return [
            Claim(
                id=r[0],
                subject=r[1],
                attribute=r[2],
                value=r[3],
                unit=r[4],
                scope=r[5],
                conditions=r[6],
                file=r[7],
                line=r[8],
                quote=r[9],
            )
            for r in rows
        ]

    def delete_claims_for_file(self, file: str) -> int:
        """Delete all claims belonging to a specific file and return the deleted count."""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM claims WHERE file = ?", (file,))
            return cur.rowcount

    def count(self) -> int:
        """Return the total number of stored claims."""
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM claims").fetchone()
        return int(row[0]) if row else 0

    def clear(self) -> None:
        """Remove all claims from the store."""
        with self._connect() as conn:
            conn.execute("DELETE FROM claims")
