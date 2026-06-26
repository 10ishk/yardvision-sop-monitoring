"""OpenCV visualization utilities for YardVision frames."""

from __future__ import annotations

from typing import Any


ZONE_COLORS = {
    "dock": (31, 119, 180),
    "loading": (44, 160, 44),
    "restricted": (214, 39, 40),
    "safety": (188, 189, 34),
    "queue": (148, 103, 189),
}

LABEL_COLORS = {
    "person": (42, 117, 181),
    "truck": (24, 120, 80),
    "car": (40, 150, 140),
    "bus": (60, 125, 190),
    "forklift": (200, 120, 30),
    "pallet": (120, 85, 40),
    "package": (130, 90, 140),
    "box": (130, 90, 140),
}


def draw_roi_zones(frame: Any, zones: list[dict[str, Any]]) -> Any:
    import cv2
    import numpy as np

    output = frame.copy()
    overlay = frame.copy()
    for zone in zones:
        points = np.array(zone["points"], dtype=np.int32)
        color = ZONE_COLORS.get(zone.get("zone_type"), (120, 120, 120))
        cv2.polylines(output, [points], isClosed=True, color=color, thickness=2)
        cv2.fillPoly(overlay, [points], color=color)
        anchor = tuple(points[0])
        cv2.putText(
            output,
            zone.get("zone_name", zone.get("zone_id", "zone")),
            (int(anchor[0]), max(18, int(anchor[1]) - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            color,
            2,
        )
    return cv2.addWeighted(overlay, 0.14, output, 0.86, 0)


def draw_detections(frame: Any, detections: list[dict[str, Any]]) -> Any:
    import cv2

    output = frame.copy()
    for detection in detections:
        x1, y1, x2, y2 = [int(v) for v in detection["bbox"]]
        label = detection["label"]
        confidence = float(detection.get("confidence", 0.0))
        color = LABEL_COLORS.get(label, (60, 60, 60))
        cv2.rectangle(output, (x1, y1), (x2, y2), color, 2)
        text = f"{label} {confidence:.2f}"
        cv2.rectangle(output, (x1, max(0, y1 - 24)), (x1 + max(90, len(text) * 10), y1), color, -1)
        cv2.putText(output, text, (x1 + 4, max(16, y1 - 7)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    return output


def draw_alerts(frame: Any, events: list[dict[str, Any]]) -> Any:
    import cv2

    output = frame.copy()
    for index, event in enumerate(events[:5]):
        y = 28 + index * 30
        severity = event.get("severity", "info")
        color = (40, 40, 220) if severity == "critical" else (30, 140, 210) if severity == "warning" else (40, 130, 80)
        message = event.get("alert_message", "Alert")
        cv2.rectangle(output, (16, y - 21), (760, y + 5), color, -1)
        cv2.putText(output, message[:90], (24, y - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
    return output


def annotate_frame(
    frame: Any,
    zones: list[dict[str, Any]],
    detections: list[dict[str, Any]],
    events: list[dict[str, Any]] | None = None,
) -> Any:
    output = draw_roi_zones(frame, zones)
    output = draw_detections(output, detections)
    if events:
        output = draw_alerts(output, events)
    return output
