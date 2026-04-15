"""SQLite operations for company and application tracking."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from jobster.config import CONFIG_DIR

DB_PATH = CONFIG_DIR / "jobster.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT UNIQUE NOT NULL,
    country TEXT,
    contact_email TEXT,
    form_url TEXT,
    description TEXT,
    status TEXT NOT NULL DEFAULT 'NEW',
    created_at TEXT NOT NULL,
    applied_at TEXT,
    response TEXT
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id),
    method TEXT NOT NULL,  -- 'email' or 'form'
    cover_letter_path TEXT,
    sent_at TEXT NOT NULL,
    notes TEXT
);
"""


@dataclass
class Company:
    id: int | None
    name: str
    url: str
    country: str | None
    contact_email: str | None
    form_url: str | None
    description: str | None
    status: str
    created_at: str
    applied_at: str | None
    response: str | None


def get_connection() -> sqlite3.Connection:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.close()


def upsert_company(
    conn: sqlite3.Connection,
    *,
    name: str,
    url: str,
    country: str | None = None,
    contact_email: str | None = None,
    form_url: str | None = None,
    description: str | None = None,
) -> int:
    """Insert or update a company. Returns the row id."""
    now = datetime.now().isoformat()
    try:
        cursor = conn.execute(
            """INSERT INTO companies (name, url, country, contact_email, form_url, description, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 'NEW', ?)""",
            (name, url, country, contact_email, form_url, description, now),
        )
        conn.commit()
        return cursor.lastrowid  # type: ignore[return-value]
    except sqlite3.IntegrityError:
        # URL already exists — update contact info if we have better data
        conn.execute(
            """UPDATE companies
               SET contact_email = COALESCE(?, contact_email),
                   form_url = COALESCE(?, form_url),
                   description = COALESCE(?, description),
                   country = COALESCE(?, country),
                   name = COALESCE(?, name)
               WHERE url = ?""",
            (contact_email, form_url, description, country, name, url),
        )
        conn.commit()
        row = conn.execute("SELECT id FROM companies WHERE url = ?", (url,)).fetchone()
        return row["id"]


def get_companies(
    conn: sqlite3.Connection,
    *,
    status: str | None = None,
    country: str | None = None,
    limit: int | None = None,
) -> list[Company]:
    query = "SELECT * FROM companies WHERE 1=1"
    params: list = []
    if status:
        query += " AND status = ?"
        params.append(status)
    if country:
        query += " AND country = ?"
        params.append(country)
    query += " ORDER BY created_at DESC"
    if limit:
        query += " LIMIT ?"
        params.append(limit)
    rows = conn.execute(query, params).fetchall()
    return [Company(**dict(r)) for r in rows]


def get_known_urls(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT url FROM companies").fetchall()
    return {row["url"] for row in rows}


def update_company_status(
    conn: sqlite3.Connection,
    company_id: int,
    status: str,
) -> None:
    applied_at = datetime.now().isoformat() if status == "APPLIED" else None
    if applied_at:
        conn.execute(
            "UPDATE companies SET status = ?, applied_at = ? WHERE id = ?",
            (status, applied_at, company_id),
        )
    else:
        conn.execute(
            "UPDATE companies SET status = ? WHERE id = ?",
            (status, company_id),
        )
    conn.commit()


def record_application(
    conn: sqlite3.Connection,
    *,
    company_id: int,
    method: str,
    cover_letter_path: str | None = None,
    notes: str | None = None,
) -> None:
    now = datetime.now().isoformat()
    conn.execute(
        """INSERT INTO applications (company_id, method, cover_letter_path, sent_at, notes)
           VALUES (?, ?, ?, ?, ?)""",
        (company_id, method, cover_letter_path, now, notes),
    )
    conn.commit()
