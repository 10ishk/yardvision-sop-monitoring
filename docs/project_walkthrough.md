# Project Walkthrough

1. Start the app with `streamlit run app/streamlit_app.py`.
2. Open Video Monitor.
3. Keep Simulation mode enabled for the first run.
4. Process the feed to generate deterministic logistics detections.
5. Review the latest annotated frame and alert feed.
6. Open Event Log to review events, mark false positives, and add notes.
7. Open SOP Compliance Summary to inspect KPIs and charts.
8. Open Zone Configuration to tune thresholds or rename ROI zones.
9. Open Evidence Gallery to inspect saved event snapshots.

For a real video file, upload a small sample video and disable Simulation mode. If YOLO model download fails, the detector automatically falls back to simulation detections.
