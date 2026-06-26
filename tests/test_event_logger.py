from pathlib import Path

from src.event_logger import EventLogger


def test_event_logger_insert_review_and_export(tmp_path):
    db_path = tmp_path / "yardvision.db"
    logger = EventLogger(db_path=db_path, schema_path=Path("database/schema.sql"))

    event_id = logger.insert_event(
        {
            "video_source": "simulation",
            "frame_number": 10,
            "timestamp": 1.5,
            "event_type": "restricted_zone_entry",
            "severity": "critical",
            "zone_id": "restricted_1",
            "detected_objects": ["person"],
            "confidence_score": 0.92,
            "alert_message": "Person entered Restricted Storage Area",
            "evidence_image_path": "outputs/evidence_snapshots/sample.jpg",
        }
    )

    logger.update_review_status(event_id, reviewed=True, false_positive=True, reviewer_notes="Shadow near zone line")
    events = logger.list_events()
    export_path = logger.export_csv(tmp_path / "events.csv")

    assert events[0]["event_id"] == event_id
    assert events[0]["reviewed_flag"] == 1
    assert events[0]["false_positive_flag"] == 1
    assert export_path.exists()
