# Architecture

YardVision is organized as a local Streamlit app backed by modular Python services.

```mermaid
flowchart LR
    A["Video, webcam, RTSP placeholder, or simulation"] --> B["Detector"]
    B --> C["ROI zone assignment"]
    C --> D["SOP rule engine"]
    D --> E["Evidence snapshots"]
    D --> F["SQLite event log"]
    F --> G["Streamlit dashboard"]
    E --> G
```

## Main Modules

- `src/detector.py` loads YOLOv8 when available and falls back to deterministic simulation detections.
- `src/rule_engine.py` maps detections into zones and evaluates SOP rules.
- `src/event_logger.py` owns SQLite persistence, review updates, and CSV exports.
- `src/video_processor.py` coordinates frame processing, rule evaluation, snapshots, and logging.
- `src/visualization.py` draws ROI zones, detections, and alert overlays.
- `app/streamlit_app.py` provides monitoring, review, compliance, configuration, and gallery views.
