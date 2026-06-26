# YardVision SOP Monitoring

YardVision is a computer vision proof of concept for logistics yard, dock, warehouse, hub, and port-linked operations. It turns sample camera feeds into object-level SOP events, safety alerts, evidence snapshots, and compliance dashboards.

This project is a logistics operations computer-vision POC. It does not perform face recognition, worker identification, or biometric tracking. It focuses on object-level activity, ROI zones, SOP events, and operational alerts using synthetic/sample video inputs.

## Business Problem

Logistics teams often rely on manual CCTV review to understand dock occupancy, queue buildup, restricted-zone movement, loading activity, and unattended material. That review is slow, inconsistent, and hard to audit. YardVision demonstrates how a privacy-aware CV workflow can convert video into structured operations events and reviewable evidence.

## Solution Overview

- Detect logistics objects from video, webcam, RTSP placeholders, or simulation mode.
- Map detections into configured ROI zones.
- Evaluate SOP rules for safety and operational events.
- Save timestamped evidence snapshots.
- Log events to SQLite for review, false-positive marking, notes, and CSV export.
- Present operational summaries through a Streamlit dashboard.

## Dashboard Screenshot

![YardVision SOP compliance dashboard](screenshots/dashboard.png)

## Tech Stack

- Python
- OpenCV
- YOLOv8 through `ultralytics`
- Streamlit
- SQLite
- pandas, numpy
- Plotly
- Pillow

## SOP Rules Implemented

- Restricted zone entry by a person or forklift.
- Dock occupancy dwell-time alert for trucks.
- Loading/unloading activity when people, vehicles, and pallets/packages align in a loading zone.
- Forklift breach inside a pedestrian safety zone.
- Queue buildup near gate or yard zones.
- Unattended pallet/package dwell-time alert.

## Project Structure

```text
yardvision-sop-monitoring/
|-- app/
|   `-- streamlit_app.py
|-- config/
|   |-- roi_zones.json
|   `-- settings.json
|-- database/
|   `-- schema.sql
|-- docs/
|   |-- architecture.md
|   |-- business_problem.md
|   |-- data_dictionary.md
|   |-- privacy_and_ethics.md
|   |-- project_walkthrough.md
|   `-- sop_rules.md
|-- src/
|   |-- detector.py
|   |-- event_logger.py
|   |-- rule_engine.py
|   |-- simulation.py
|   |-- video_processor.py
|   `-- visualization.py
|-- tests/
|-- README.md
|-- requirements.txt
`-- .env.example
```

## How To Run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

On macOS or Linux, activate the environment with:

```bash
source .venv/bin/activate
```

## Demo Inputs

The app works without external media by using simulation mode. Simulation mode generates logistics-style detections and can create a small synthetic demo video locally from the dashboard. If you use stock footage, use a clearly free source and document the license in project notes before adding the media to any public distribution.

Large raw videos and model weights are ignored by git. Keep demo media small or generate it locally.

## How To Test

```bash
python -m pytest
```

Manual validation:

1. Start the Streamlit app.
2. Open Video Monitor.
3. Enable simulation mode.
4. Process a synthetic feed or uploaded sample.
5. Confirm ROI zones, bounding boxes, alerts, snapshots, and database events appear.
6. Open Event Log and mark events reviewed or false positive.
7. Open SOP Compliance Summary and confirm charts update from SQLite data.

## Configuration

ROI zones live in `config/roi_zones.json`. Runtime settings live in `config/settings.json`.

Key settings:

- `frame_skip`: number of frames skipped between processing steps.
- `confidence_threshold`: minimum detection confidence.
- `snapshot_on_alert`: saves evidence images when alerts are created.
- `save_annotated_video`: reserved for annotated export.
- `simulation_mode`: forces generated detections.

## Example Event Log

```json
{
  "event_type": "restricted_zone_entry",
  "severity": "critical",
  "zone_id": "restricted_1",
  "detected_objects": ["person"],
  "confidence_score": 0.91,
  "alert_message": "Person entered Restricted Storage Area"
}
```

## Limitations

- Pretrained YOLO models may not detect forklifts, pallets, or packages reliably without custom training.
- RTSP support is represented as a validated input path, but multi-camera stream management is outside v1.
- Simulation mode is intentionally deterministic so tests and demos remain reliable.
- This POC is not a production safety system.

## Future Improvements

- Custom forklift, pallet, and package detection model.
- PPE detection where appropriate and privacy-safe.
- Multi-camera RTSP orchestration.
- Alert notification simulation.
- Heatmaps and dwell-time analytics.
- Role-based dashboard views.
- Edge deployment notes.
