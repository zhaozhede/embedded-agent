import sqlite3
from pathlib import Path
from app.config import DB_PATH


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS documents (
            doc_id TEXT PRIMARY KEY,
            filename TEXT NOT NULL,
            sha256 TEXT NOT NULL UNIQUE,
            size_bytes INTEGER NOT NULL,
            page_count INTEGER,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            source_path TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS jobs (
            job_id TEXT PRIMARY KEY,
            doc_id TEXT NOT NULL,
            status TEXT NOT NULL,
            total_pages INTEGER DEFAULT 0,
            parsed_pages INTEGER DEFAULT 0,
            failed_pages INTEGER DEFAULT 0,
            started_at TEXT,
            finished_at TEXT,
            error_message TEXT,
            FOREIGN KEY(doc_id) REFERENCES documents(doc_id)
        );

        CREATE TABLE IF NOT EXISTS pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_id TEXT NOT NULL,
            page_no INTEGER NOT NULL,
            page_type TEXT NOT NULL,
            needs_vision INTEGER NOT NULL,
            status TEXT NOT NULL,
            json_path TEXT NOT NULL,
            warning_count INTEGER DEFAULT 0,
            UNIQUE(doc_id, page_no)
        );

        CREATE TABLE IF NOT EXISTS figures (
            figure_id TEXT PRIMARY KEY,
            doc_id TEXT NOT NULL,
            page_no INTEGER NOT NULL,
            figure_type TEXT,
            image_path TEXT NOT NULL,
            json_path TEXT,
            confidence REAL,
            status TEXT NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()
