"""SQLite-backed event logging and review workflow helpers."""

from __future__ import annotations

import csv
import json
import os
import sqlite3
from pathlib import Path
from typing import Any


DEFAULT_DB_PATH = Path(os.getenv("YARDVISION_DB_PATH", "database/yardvision.db"))
SCHEMA_PATH = Path("database/schema.sql")


class EventLogger:
    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH, schema_path: str | Path = SCHEMA_PATH) -> None:
        self.db_path = Path(db_path)
        self.schema_path = Path(schema_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def initialize(self) -> None:
        schema = self.schema_path.read_text(encoding="utf-8")
        with self._connect() as conn:
            conn.executescript(schema)

    def insert_event(self, event: dict[str, Any]) -> int:
        detected_objects = event.get("detected_objects", [])
        if not isinstance(detected_objects, str):
            detected_objects = json.dumps(detected_objects)

        payload = {
            "video_source": event.get("video_source", "unknown"),
            "frame_number": int(event.get("frame_number", 0)),
            "timestamp": float(event.get("timestamp", 0.0)),
            "event_type": event["event_type"],
            "severity": event.get("severity", "info"),
            "zone_id": event.get("zone_id"),
            "detected_objects": detected_objects,
            "confidence_score": float(event.get("confidence_score", 0.0)),
            "alert_message": event.get("alert_message", ""),
            "evidence_image_path": event.get("evidence_image_path"),
        }
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO events (
                    video_source, frame_number, timestamp, event_type, severity, zone_id,
                    detected_objects, confidence_score, alert_message, evidence_image_path
                )
                VALUES (
                    :video_source, :frame_number, :timestamp, :event_type, :severity, :zone_id,
                    :detected_objects, :confidence_score, :alert_message, :evidence_image_path
                )
                """,
                payload,
            )
            return int(cursor.lastrowid)

    def list_events(
        self,
        event_type: str | None = None,
        severity: str | None = None,
        zone_id: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM events WHERE 1=1"
        params: list[Any] = []
        if event_type and event_type != "All":
            query += " AND event_type = ?"
            params.append(event_type)
        if severity and severity != "All":
            query += " AND severity = ?"
            params.append(severity)
        if zone_id and zone_id != "All":
            query += " AND zone_id = ?"
            params.append(zone_id)
        query += " ORDER BY event_id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(int(limit))

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def update_review_status(
        self,
        event_id: int,
        reviewed: bool,
        false_positive: bool,
        reviewer_notes: str | None = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE events
                SET reviewed_flag = ?, false_positive_flag = ?, reviewer_notes = ?
                WHERE event_id = ?
                """,
                (int(reviewed), int(false_positive), reviewer_notes, int(event_id)),
            )

    def export_csv(self, output_path: str | Path) -> Path:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        events = self.list_events()
        columns = [
            "event_id",
            "video_source",
            "frame_number",
            "timestamp",
            "event_type",
            "severity",
            "zone_id",
            "detected_objects",
            "confidence_score",
            "alert_message",
            "evidence_image_path",
            "reviewed_flag",
            "false_positive_flag",
            "reviewer_notes",
            "created_at",
        ]
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            for event in events:
                writer.writerow({column: event.get(column) for column in columns})
        return output

    def summary(self) -> dict[str, Any]:
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            critical = conn.execute("SELECT COUNT(*) FROM events WHERE severity = 'critical'").fetchone()[0]
            reviewed = conn.execute("SELECT COUNT(*) FROM events WHERE reviewed_flag = 1").fetchone()[0]
            false_positive = conn.execute("SELECT COUNT(*) FROM events WHERE false_positive_flag = 1").fetchone()[0]
        return {
            "total_events": total,
            "critical_alerts": critical,
            "reviewed_percent": round((reviewed / total) * 100, 2) if total else 0.0,
            "false_positive_rate": round((false_positive / total) * 100, 2) if total else 0.0,
        }

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        try:
            item["detected_objects"] = json.loads(item["detected_objects"])
        except (TypeError, json.JSONDecodeError):
            pass
        return item
