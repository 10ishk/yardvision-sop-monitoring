# Data Dictionary

## events

| Field | Type | Description |
| --- | --- | --- |
| event_id | integer | Unique event identifier. |
| video_source | text | Source path, webcam index, RTSP URL, or simulation. |
| frame_number | integer | Frame number where the event was generated. |
| timestamp | real | Video timestamp in seconds. |
| event_type | text | SOP rule category. |
| severity | text | `info`, `warning`, or `critical`. |
| zone_id | text | ROI zone associated with the event. |
| detected_objects | text | JSON list of labels involved in the event. |
| confidence_score | real | Highest detection confidence for involved objects. |
| alert_message | text | User-facing alert summary. |
| evidence_image_path | text | Snapshot path when evidence capture is enabled. |
| reviewed_flag | integer | `1` when reviewed by an operator. |
| false_positive_flag | integer | `1` when marked false positive. |
| reviewer_notes | text | Optional review note. |
| created_at | text | SQLite creation timestamp. |
