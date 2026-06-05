"""Persistence helpers for anonymous relay mappings."""

import os
import sqlite3
from typing import List, Optional, Tuple


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, "anon_relays.db")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS anon_relays (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                control_chat_id INTEGER NOT NULL,
                target_chat_id INTEGER NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_anon_relays_control
            ON anon_relays (control_chat_id)
            """
        )


def list_relays() -> List[Tuple[int, int]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT control_chat_id, target_chat_id
            FROM anon_relays
            ORDER BY control_chat_id, target_chat_id
            """
        ).fetchall()
    return [(int(r["control_chat_id"]), int(r["target_chat_id"])) for r in rows]


def add_relay(control_chat_id: int, target_chat_id: int) -> Tuple[bool, Optional[int]]:
    """Return (added, existing_control_chat_id)."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT control_chat_id FROM anon_relays WHERE target_chat_id = ?",
            (target_chat_id,),
        ).fetchone()
        if row:
            return False, int(row["control_chat_id"])
        conn.execute(
            """
            INSERT INTO anon_relays (control_chat_id, target_chat_id)
            VALUES (?, ?)
            """,
            (control_chat_id, target_chat_id),
        )
    return True, None


def remove_relay(control_chat_id: int, target_chat_id: int) -> bool:
    with _connect() as conn:
        cur = conn.execute(
            """
            DELETE FROM anon_relays
            WHERE control_chat_id = ? AND target_chat_id = ?
            """,
            (control_chat_id, target_chat_id),
        )
    return cur.rowcount > 0


def clear_control_relays(control_chat_id: int) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "DELETE FROM anon_relays WHERE control_chat_id = ?",
            (control_chat_id,),
        )
    return int(cur.rowcount)


initialize()

