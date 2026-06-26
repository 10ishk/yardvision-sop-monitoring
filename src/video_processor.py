"""Video processing pipeline for YardVision."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from src.detector import ObjectDetector
from src.event_logger import EventLogger
from src.rule_engine import evaluate_sop_rules
from src.simulation import FRAME_HEIGHT, FRAME_WIDTH, generate_synthetic_frame
from src.visualization import annotate_frame


CONFIG_DIR = Path("config")
OUTPUT_DIR = Path("outputs")


def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_zones(path: str | Path = CONFIG_DIR / "roi_zones.json") -> list[dict[str, Any]]:
    return load_json(path).get("zones", [])


def load_settings(path: str | Path = CONFIG_DIR / "settings.json") -> dict[str, Any]:
    return load_json(path)


class VideoProcessor:
    def __init__(
        self,
        settings_path: str | Path = CONFIG_DIR / "settings.json",
        zones_path: str | Path = CONFIG_DIR / "roi_zones.json",
        db_path: str | Path = "database/yardvision.db",
    ) -> None:
        self.settings_path = Path(settings_path)
        self.zones_path = Path(zones_path)
        self.settings = load_settings(self.settings_path)
        self.zones = load_zones(self.zones_path)
        self.logger = EventLogger(db_path=db_path)
        self.state: dict[str, Any] = {"thresholds": self.settings}

    def process(
        self,
        source: str | int | None = None,
        simulation_mode: bool | None = None,
        max_frames: int = 120,
    ) -> dict[str, Any]:
        effective_simulation = self.settings.get("simulation_mode", False) if simulation_mode is None else simulation_mode
        detector = ObjectDetector(
            confidence_threshold=float(self.settings.get("confidence_threshold", 0.45)),
            simulation_mode=bool(effective_simulation),
        )

        if effective_simulation or source in (None, ""):
            return self._process_simulation(detector, max_frames=max_frames)
        return self._process_capture(source, detector, max_frames=max_frames)

    def _process_simulation(self, detector: ObjectDetector, max_frames: int) -> dict[str, Any]:
        processed_events = []
        last_frame = None
        last_detections = []
        last_events = []
        started_at = time.time()
        frame_skip = max(1, int(self.settings.get("frame_skip", 5)))

        for frame_number in range(0, max_frames, frame_skip):
            frame = generate_synthetic_frame(frame_number, width=FRAME_WIDTH, height=FRAME_HEIGHT)
            timestamp = frame_number / 12.0
            detections = detector.detect(frame, frame_number=frame_number)
            events = self._handle_events(
                events=evaluate_sop_rules(detections, self.zones, self.state, frame_number, timestamp),
                frame=frame,
                source_name="simulation",
            )
            annotated = annotate_frame(frame, self.zones, detections, events)
            processed_events.extend(events)
            last_frame = annotated
            last_detections = detections
            last_events = events

        return {
            "source": "simulation",
            "processed_frames": max_frames,
            "duration_seconds": round(time.time() - started_at, 2),
            "events": processed_events,
            "last_frame": last_frame,
            "last_detections": last_detections,
            "last_events": last_events,
            "model_load_error": detector.model_load_error,
        }

    def _process_capture(self, source: str | int, detector: ObjectDetector, max_frames: int) -> dict[str, Any]:
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("OpenCV is required for video processing.") from exc

        capture = cv2.VideoCapture(source)
        if not capture.isOpened():
            raise RuntimeError(f"Unable to open video source: {source}")

        frame_skip = max(1, int(self.settings.get("frame_skip", 5)))
        fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
        frame_number = 0
        processed = 0
        processed_events = []
        last_frame = None
        last_detections = []
        last_events = []
        started_at = time.time()

        while processed < max_frames:
            ok, frame = capture.read()
            if not ok:
                break
            if frame_number % frame_skip != 0:
                frame_number += 1
                continue
            timestamp = frame_number / fps
            detections = detector.detect(frame, frame_number=frame_number)
            events = self._handle_events(
                events=evaluate_sop_rules(detections, self.zones, self.state, frame_number, timestamp),
                frame=frame,
                source_name=str(source),
            )
            annotated = annotate_frame(frame, self.zones, detections, events)
            processed_events.extend(events)
            last_frame = annotated
            last_detections = detections
            last_events = events
            processed += 1
            frame_number += 1

        capture.release()
        return {
            "source": str(source),
            "processed_frames": processed,
            "duration_seconds": round(time.time() - started_at, 2),
            "events": processed_events,
            "last_frame": last_frame,
            "last_detections": last_detections,
            "last_events": last_events,
            "model_load_error": detector.model_load_error,
        }

    def _handle_events(self, events: list[dict[str, Any]], frame: Any, source_name: str) -> list[dict[str, Any]]:
        for event in events:
            event["video_source"] = source_name
            if self.settings.get("snapshot_on_alert", True):
                event["evidence_image_path"] = str(self._save_snapshot(frame, event))
            event_id = self.logger.insert_event(event)
            event["event_id"] = event_id
        return events

    def _save_snapshot(self, frame: Any, event: dict[str, Any]) -> Path:
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("OpenCV is required to save evidence snapshots.") from exc

        snapshot_dir = OUTPUT_DIR / "evidence_snapshots"
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        safe_type = str(event.get("event_type", "event")).replace(" ", "_")
        path = snapshot_dir / f"{safe_type}_frame_{event.get('frame_number', 0)}_{int(time.time() * 1000)}.jpg"
        cv2.imwrite(str(path), frame)
        return path
