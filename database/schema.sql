CREATE TABLE IF NOT EXISTS events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_source TEXT NOT NULL,
    frame_number INTEGER NOT NULL,
    timestamp REAL NOT NULL,
    event_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    zone_id TEXT,
    detected_objects TEXT NOT NULL,
    confidence_score REAL NOT NULL,
    alert_message TEXT NOT NULL,
    evidence_image_path TEXT,
    reviewed_flag INTEGER NOT NULL DEFAULT 0,
    false_positive_flag INTEGER NOT NULL DEFAULT 0,
    reviewer_notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_severity ON events(severity);
CREATE INDEX IF NOT EXISTS idx_events_zone ON events(zone_id);
CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp);
