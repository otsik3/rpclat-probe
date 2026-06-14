"""SQLite persistence for probe runs and their samples."""

from __future__ import annotations

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id),
    endpoint TEXT NOT NULL,
    ok INTEGER NOT NULL,
    latency_ms REAL NOT NULL,
    block INTEGER,
    error TEXT
);
"""


def connect(path):
    """Open a connection that returns rows addressable by name."""
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def init_db(connection):
    """Create tables when they are missing."""
    connection.executescript(SCHEMA)
    connection.commit()


def start_run(connection, started_at):
    """Insert a run row and return its identifier."""
    cursor = connection.execute(
        "INSERT INTO runs (started_at) VALUES (?)", (started_at,)
    )
    connection.commit()
    return int(cursor.lastrowid)


def save_samples(connection, run_id, samples):
    """Write every sample for a run and return the row count."""
    rows = [
        (run_id, sample.endpoint, int(sample.ok), sample.latency_ms, sample.block, sample.error)
        for sample in samples
    ]
    connection.executemany(
        "INSERT INTO samples (run_id, endpoint, ok, latency_ms, block, error)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        rows,
    )
    connection.commit()
    return len(rows)


def latest_blocks(connection):
    """Highest block seen per endpoint across all runs."""
    cursor = connection.execute(
        "SELECT endpoint, MAX(block) AS block, COUNT(*) AS samples"
        " FROM samples WHERE ok = 1 GROUP BY endpoint ORDER BY endpoint"
    )
    return [dict(row) for row in cursor.fetchall()]


def endpoint_averages(connection):
    """Mean latency per endpoint, fastest first."""
    cursor = connection.execute(
        "SELECT endpoint, AVG(latency_ms) AS avg_ms, COUNT(*) AS samples"
        " FROM samples WHERE ok = 1 GROUP BY endpoint ORDER BY avg_ms"
    )
    return [dict(row) for row in cursor.fetchall()]
