from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.event_logger import EventLogger
from src.simulation import create_demo_video
from src.video_processor import VideoProcessor, load_settings, load_zones


CONFIG_DIR = ROOT / "config"
OUTPUT_DIR = ROOT / "outputs"
DB_PATH = ROOT / "database" / "yardvision.db"
SETTINGS_PATH = CONFIG_DIR / "settings.json"
ZONES_PATH = CONFIG_DIR / "roi_zones.json"


st.set_page_config(page_title="YardVision SOP Monitoring", page_icon="YV", layout="wide")


def main() -> None:
    _ensure_runtime_dirs()
    st.sidebar.title("YardVision")
    page = st.sidebar.radio(
        "View",
        ["Video Monitor", "Event Log", "SOP Compliance Summary", "Zone Configuration", "Evidence Gallery"],
    )

    if page == "Video Monitor":
        video_monitor_page()
    elif page == "Event Log":
        event_log_page()
    elif page == "SOP Compliance Summary":
        compliance_summary_page()
    elif page == "Zone Configuration":
        zone_configuration_page()
    else:
        evidence_gallery_page()


def video_monitor_page() -> None:
    st.title("Video Monitor")
    settings = load_settings(SETTINGS_PATH)
    simulation_mode = st.toggle("Simulation mode", value=bool(settings.get("simulation_mode", True)))
    max_frames = st.slider("Frames to process", min_value=20, max_value=360, value=120, step=20)

    input_mode = _mode_selector("Input", ["Simulation", "Video file", "Webcam", "RTSP placeholder"], default="Simulation")
    source: str | int | None = None

    if input_mode == "Video file":
        uploaded = st.file_uploader("Upload a sample video", type=["mp4", "avi", "mov", "mkv"])
        if uploaded:
            temp_path = Path(tempfile.gettempdir()) / f"yardvision_{uploaded.name}"
            temp_path.write_bytes(uploaded.getbuffer())
            source = str(temp_path)
            simulation_mode = False
    elif input_mode == "Webcam":
        source = 0
        simulation_mode = False
    elif input_mode == "RTSP placeholder":
        source = st.text_input("RTSP URL", placeholder="rtsp://camera.example.local/stream")
        simulation_mode = False
    else:
        simulation_mode = True

    col_a, col_b = st.columns([1, 1])
    with col_a:
        process_clicked = st.button("Process feed", type="primary", use_container_width=True)
    with col_b:
        if st.button("Generate synthetic demo video", use_container_width=True):
            demo_path = create_demo_video(ROOT / "data" / "videos" / "yardvision_synthetic_demo.mp4")
            st.success(f"Created {demo_path}")

    if process_clicked:
        try:
            processor = VideoProcessor(settings_path=SETTINGS_PATH, zones_path=ZONES_PATH, db_path=DB_PATH)
            with st.spinner("Processing frames and evaluating SOP rules..."):
                result = processor.process(source=source, simulation_mode=simulation_mode, max_frames=max_frames)
            _render_processing_result(result)
        except Exception as exc:
            st.error(str(exc))

    st.subheader("Recent alerts")
    recent_events = EventLogger(DB_PATH).list_events(limit=10)
    if recent_events:
        st.dataframe(pd.DataFrame(recent_events), use_container_width=True, hide_index=True)
    else:
        st.info("No alerts have been logged yet.")


def event_log_page() -> None:
    st.title("Event Log")
    logger = EventLogger(DB_PATH)
    events = logger.list_events()
    if not events:
        st.info("No events are available yet. Run the Video Monitor in simulation mode to generate sample alerts.")
        return

    event_types = ["All"] + sorted({event["event_type"] for event in events})
    severities = ["All"] + sorted({event["severity"] for event in events})
    zones = ["All"] + sorted({event["zone_id"] for event in events if event.get("zone_id")})
    filter_cols = st.columns(3)
    event_type = filter_cols[0].selectbox("Event type", event_types)
    severity = filter_cols[1].selectbox("Severity", severities)
    zone_id = filter_cols[2].selectbox("Zone", zones)

    filtered = logger.list_events(event_type=event_type, severity=severity, zone_id=zone_id)
    st.dataframe(pd.DataFrame(filtered), use_container_width=True, hide_index=True)

    st.subheader("Review selected event")
    selected_id = st.selectbox("Event ID", [event["event_id"] for event in filtered])
    selected = next(event for event in filtered if event["event_id"] == selected_id)
    reviewed = st.checkbox("Reviewed", value=bool(selected["reviewed_flag"]))
    false_positive = st.checkbox("False positive", value=bool(selected["false_positive_flag"]))
    notes = st.text_area("Reviewer notes", value=selected.get("reviewer_notes") or "")
    if st.button("Save review status", type="primary"):
        logger.update_review_status(selected_id, reviewed, false_positive, notes)
        st.success("Review status saved.")

    evidence_path = selected.get("evidence_image_path")
    if evidence_path and Path(evidence_path).exists():
        st.image(str(ROOT / evidence_path if not Path(evidence_path).is_absolute() else evidence_path), caption=selected["alert_message"])

    if st.button("Export event report CSV"):
        report_path = logger.export_csv(OUTPUT_DIR / "reports" / "yardvision_events.csv")
        st.success(f"Exported {report_path}")


def compliance_summary_page() -> None:
    st.title("SOP Compliance Summary")
    logger = EventLogger(DB_PATH)
    events = logger.list_events()
    summary = logger.summary()

    kpi_row_a = st.columns(2)
    kpi_row_b = st.columns(2)
    kpi_row_a[0].metric("Total events", summary["total_events"])
    kpi_row_a[1].metric("Critical alerts", summary["critical_alerts"])
    kpi_row_b[0].metric("Reviewed", f"{summary['reviewed_percent']}%")
    kpi_row_b[1].metric("False positive rate", f"{summary['false_positive_rate']}%")

    if not events:
        st.info("No events are available for charts yet.")
        return

    df = pd.DataFrame(events)
    chart_cols = st.columns(2)
    with chart_cols[0]:
        st.plotly_chart(px.histogram(df, x="event_type", title="Events by Type"), use_container_width=True)
        st.plotly_chart(px.histogram(df, x="zone_id", title="Events by Zone"), use_container_width=True)
    with chart_cols[1]:
        st.plotly_chart(px.histogram(df, x="severity", title="Severity Distribution"), use_container_width=True)
        df["event_hour"] = (df["timestamp"] // 3600).astype(int)
        st.plotly_chart(px.histogram(df, x="event_hour", title="Events by Video Hour"), use_container_width=True)


def zone_configuration_page() -> None:
    st.title("Zone Configuration")
    settings = load_settings(SETTINGS_PATH)
    zones_payload = json.loads(ZONES_PATH.read_text(encoding="utf-8"))
    zones = zones_payload["zones"]

    st.subheader("Thresholds")
    settings["frame_skip"] = st.number_input("Frame skip", min_value=1, max_value=60, value=int(settings.get("frame_skip", 5)))
    settings["confidence_threshold"] = st.slider(
        "Confidence threshold",
        min_value=0.05,
        max_value=0.95,
        value=float(settings.get("confidence_threshold", 0.45)),
        step=0.05,
    )
    settings["dock_occupancy_seconds"] = st.number_input(
        "Dock occupancy threshold seconds",
        min_value=1,
        max_value=600,
        value=int(settings.get("dock_occupancy_seconds", 8)),
    )
    settings["queue_vehicle_limit"] = st.number_input(
        "Queue vehicle limit",
        min_value=1,
        max_value=20,
        value=int(settings.get("queue_vehicle_limit", 2)),
    )
    settings["queue_buildup_seconds"] = st.number_input(
        "Queue buildup threshold seconds",
        min_value=1,
        max_value=600,
        value=int(settings.get("queue_buildup_seconds", 6)),
    )
    settings["unattended_seconds"] = st.number_input(
        "Unattended package threshold seconds",
        min_value=1,
        max_value=600,
        value=int(settings.get("unattended_seconds", 8)),
    )
    settings["snapshot_on_alert"] = st.checkbox("Save evidence snapshots", value=bool(settings.get("snapshot_on_alert", True)))
    settings["simulation_mode"] = st.checkbox("Default to simulation mode", value=bool(settings.get("simulation_mode", True)))

    st.subheader("ROI zones")
    editable = pd.DataFrame(
        [
            {
                "zone_id": zone["zone_id"],
                "zone_name": zone["zone_name"],
                "zone_type": zone["zone_type"],
                "points": json.dumps(zone["points"]),
            }
            for zone in zones
        ]
    )
    edited = st.data_editor(editable, use_container_width=True, hide_index=True)

    if st.button("Save configuration", type="primary"):
        SETTINGS_PATH.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        updated_zones = []
        for _, row in edited.iterrows():
            updated_zones.append(
                {
                    "zone_id": row["zone_id"],
                    "zone_name": row["zone_name"],
                    "zone_type": row["zone_type"],
                    "points": json.loads(row["points"]),
                }
            )
        ZONES_PATH.write_text(json.dumps({"zones": updated_zones}, indent=2), encoding="utf-8")
        st.success("Configuration saved.")


def evidence_gallery_page() -> None:
    st.title("Evidence Gallery")
    logger = EventLogger(DB_PATH)
    events = [event for event in logger.list_events() if event.get("evidence_image_path")]
    if not events:
        st.info("No evidence snapshots are available yet.")
        return

    event_types = ["All"] + sorted({event["event_type"] for event in events})
    severities = ["All"] + sorted({event["severity"] for event in events})
    col_a, col_b = st.columns(2)
    event_type = col_a.selectbox("Event type", event_types)
    severity = col_b.selectbox("Severity", severities)

    filtered = [
        event
        for event in events
        if (event_type == "All" or event["event_type"] == event_type)
        and (severity == "All" or event["severity"] == severity)
    ]
    for event in filtered[:24]:
        evidence = Path(event["evidence_image_path"])
        image_path = evidence if evidence.is_absolute() else ROOT / evidence
        if image_path.exists():
            st.image(str(image_path), caption=f"{event['created_at']} - {event['alert_message']}", use_column_width=True)


def _render_processing_result(result: dict) -> None:
    metric_cols = st.columns(4)
    metric_cols[0].metric("Processed frames", result["processed_frames"])
    metric_cols[1].metric("Events created", len(result["events"]))
    metric_cols[2].metric("Duration", f"{result['duration_seconds']}s")
    metric_cols[3].metric("Source", result["source"])

    if result.get("model_load_error"):
        st.warning("YOLO model could not be loaded. Simulation detections were used.")

    if result.get("last_frame") is not None:
        st.image(result["last_frame"], channels="BGR", caption="Last annotated frame", use_column_width=True)

    if result["events"]:
        st.dataframe(pd.DataFrame(result["events"]), use_container_width=True, hide_index=True)
    else:
        st.info("No SOP events were triggered in this processing run.")


def _mode_selector(label: str, options: list[str], default: str) -> str:
    if hasattr(st, "segmented_control"):
        return st.segmented_control(label, options, default=default)
    default_index = options.index(default)
    return st.radio(label, options, index=default_index, horizontal=True)


def _ensure_runtime_dirs() -> None:
    for path in [
        ROOT / "data" / "videos",
        ROOT / "data" / "sample_frames",
        ROOT / "data" / "outputs",
        ROOT / "outputs" / "evidence_snapshots",
        ROOT / "outputs" / "annotated_videos",
        ROOT / "outputs" / "reports",
        ROOT / "database",
    ]:
        path.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    main()
