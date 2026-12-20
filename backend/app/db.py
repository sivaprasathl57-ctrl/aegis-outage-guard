from __future__ import annotations

import json
import logging
from pathlib import Path
import sqlite3
import threading
from typing import Any

logger = logging.getLogger("aegis.db")


class Database:
    """PostgreSQL/TimescaleDB persistence with clean SQLite fallback for standalone runs."""

    def __init__(self, database_url: str, sqlite_path: str, infra_mode: str = "auto") -> None:
        self.database_url = database_url
        self.sqlite_path = sqlite_path
        self.infra_mode = infra_mode
        self.backend = "sqlite"
        self._lock = threading.Lock()
        self._pg_conn: Any = None
        self._sqlite_conn: sqlite3.Connection | None = None
        self._init()

    def _init(self) -> None:
        if self.infra_mode != "memory" and self.database_url.startswith("postgres"):
            try:
                import psycopg  # type: ignore

                conn = psycopg.connect(self.database_url, connect_timeout=2, autocommit=True)
                self._pg_conn = conn
                self.backend = "postgresql_timescaledb"
                logger.info("Connected to PostgreSQL/TimescaleDB")
                return
            except Exception as exc:
                if self.infra_mode == "strict":
                    raise RuntimeError(f"Strict infra mode requires Postgres: {exc}") from exc
                logger.info("PostgreSQL unavailable (%s); using SQLite fallback.", exc)

        Path(self.sqlite_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.sqlite_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        self._sqlite_conn = conn
        self._init_sqlite_schema(conn)
        self.backend = "sqlite"

    def _init_sqlite_schema(self, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                seq INTEGER PRIMARY KEY,
                event_id TEXT UNIQUE NOT NULL,
                ts TEXT NOT NULL,
                actor TEXT NOT NULL,
                role TEXT NOT NULL,
                action TEXT NOT NULL,
                target TEXT NOT NULL,
                outcome TEXT NOT NULL,
                details_json TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                entry_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS incidents (
                incident_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                severity TEXT NOT NULL,
                origin_node TEXT,
                cause_category TEXT,
                confidence REAL,
                blast_radius_pct REAL,
                summary_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS changes (
                change_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                target_node TEXT NOT NULL,
                stage_pct INTEGER NOT NULL,
                status TEXT NOT NULL,
                is_bad INTEGER NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.commit()

    def save_audit(self, entry: dict[str, Any]) -> None:
        details_json = json.dumps(entry.get("details", {}), default=str)
        with self._lock:
            if self._pg_conn is not None:
                try:
                    with self._pg_conn.cursor() as cur:
                        cur.execute(
                            """
                            INSERT INTO audit_log
                            (event_id, actor, role, action, target, outcome, details_json, prev_hash, entry_hash)
                            VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                            ON CONFLICT (event_id) DO NOTHING
                            """,
                            (
                                entry["event_id"],
                                entry["actor"],
                                entry["role"],
                                entry["action"],
                                entry["target"],
                                entry["outcome"],
                                details_json,
                                entry["prev_hash"],
                                entry["entry_hash"],
                            ),
                        )
                    return
                except Exception as exc:
                    logger.warning("Postgres audit write failed: %s", exc)
            if self._sqlite_conn is not None:
                self._sqlite_conn.execute(
                    """
                    INSERT OR IGNORE INTO audit_log
                    (seq, event_id, ts, actor, role, action, target, outcome, details_json, prev_hash, entry_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry["seq"],
                        entry["event_id"],
                        entry["ts"],
                        entry["actor"],
                        entry["role"],
                        entry["action"],
                        entry["target"],
                        entry["outcome"],
                        details_json,
                        entry["prev_hash"],
                        entry["entry_hash"],
                    ),
                )
                self._sqlite_conn.commit()

    def save_incident(self, incident: dict[str, Any]) -> None:
        payload = json.dumps(incident, default=str)
        with self._lock:
            if self._pg_conn is not None:
                try:
                    with self._pg_conn.cursor() as cur:
                        cur.execute(
                            """
                            INSERT INTO incidents
                            (incident_id, title, scenario_id, severity, status, origin_node, cause_category,
                             confidence, blast_radius_pct, summary_json)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                            ON CONFLICT (incident_id) DO UPDATE SET
                                summary_json = EXCLUDED.summary_json,
                                origin_node = EXCLUDED.origin_node,
                                cause_category = EXCLUDED.cause_category,
                                confidence = EXCLUDED.confidence
                            """,
                            (
                                incident["incident_id"],
                                incident["title"],
                                incident.get("scenario_id"),
                                incident.get("severity", "high"),
                                incident.get("status", "open"),
                                incident.get("origin_node"),
                                incident.get("cause_classification", {}).get("category"),
                                incident.get("cause_classification", {}).get("confidence", 0.0),
                                incident.get("blast_radius", {}).get("blast_radius_pct", 0.0),
                                payload,
                            ),
                        )
                    return
                except Exception as exc:
                    logger.warning("Postgres incident write failed: %s", exc)
            if self._sqlite_conn is not None:
                self._sqlite_conn.execute(
                    """
                    INSERT OR REPLACE INTO incidents
                    (incident_id, title, severity, origin_node, cause_category, confidence,
                     blast_radius_pct, summary_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        incident["incident_id"],
                        incident["title"],
                        incident.get("severity", "high"),
                        incident.get("origin_node"),
                        incident.get("cause_classification", {}).get("category"),
                        incident.get("cause_classification", {}).get("confidence", 0.0),
                        incident.get("blast_radius", {}).get("blast_radius_pct", 0.0),
                        payload,
                        incident.get("created_at", ""),
                    ),
                )
                self._sqlite_conn.commit()

    def status(self) -> dict[str, str]:
        return {"backend": self.backend}
