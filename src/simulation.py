"""Synthetic detections and demo video generation for offline YardVision demos."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np


FRAME_WIDTH = 1024
FRAME_HEIGHT = 720


def generate_synthetic_frame(frame_number: int, width: int = FRAME_WIDTH, height: int = FRAME_HEIGHT) -> np.ndarray:
    frame = np.full((height, width, 3), (238, 242, 246), dtype=np.uint8)
    try:
        import cv2

        cv2.rectangle(frame, (80, 120), (500, 430), (210, 225, 242), -1)
        cv2.rectangle(frame, (120, 300), (590, 560), (219, 238, 225), -1)
        cv2.rectangle(frame, (620, 140), (930, 460), (240, 218, 218), -1)
        cv2.rectangle(frame, (50, 500), (970, 670), (236, 230, 205), -1)
        cv2.rectangle(frame, (20, 40), (420, 150), (225, 230, 238), -1)
        cv2.putText(frame, "Dock", (95, 155), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (70, 82, 100), 2)
        cv2.putText(frame, "Restricted", (640, 175), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (90, 66, 66), 2)
        cv2.putText(frame, "Safety Zone", (70, 535), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (90, 82, 55), 2)
    except Exception:
        pass
    return frame


def generate_synthetic_detections(
    frame_number: int,
    width: int = FRAME_WIDTH,
    height: int = FRAME_HEIGHT,
) -> list[dict[str, Any]]:
    shift = min(frame_number * 2, 160)
    truck_x = 115 + min(frame_number, 110)
    forklift_y = 480 + (frame_number % 70)
    queue_offset = 10 if frame_number % 40 < 20 else 0

    detections = [
        _det("truck", 0.91, [truck_x, 180, truck_x + 220, 360]),
        _det("person", 0.88, [260 + shift // 3, 365, 305 + shift // 3, 455]),
        _det("pallet", 0.82, [350, 390, 430, 465]),
        _det("forklift", 0.86, [665, forklift_y, 800, forklift_y + 85]),
        _det("person", 0.9, [705, 230, 750, 330]),
        _det("package", 0.84, [760, 330, 830, 395]),
        _det("car", 0.83, [55 + queue_offset, 65, 145 + queue_offset, 125]),
        _det("truck", 0.87, [170 + queue_offset, 58, 305 + queue_offset, 132]),
        _det("bus", 0.78, [310 + queue_offset, 62, 415 + queue_offset, 136]),
    ]

    if frame_number % 90 > 40:
        detections.append(_det("pallet", 0.8, [650, 365, 715, 425]))
    return [_clamp_detection(d, width, height) for d in detections]


def create_demo_video(path: str | Path, seconds: int = 12, fps: int = 12) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("OpenCV is required to create a synthetic demo video.") from exc

    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (FRAME_WIDTH, FRAME_HEIGHT),
    )
    for frame_number in range(seconds * fps):
        frame = generate_synthetic_frame(frame_number)
        for detection in generate_synthetic_detections(frame_number):
            x1, y1, x2, y2 = [int(v) for v in detection["bbox"]]
            cv2.rectangle(frame, (x1, y1), (x2, y2), (40, 95, 180), 2)
            cv2.putText(
                frame,
                detection["label"],
                (x1, max(20, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (40, 95, 180),
                2,
            )
        writer.write(frame)
    writer.release()
    return output_path


def _det(label: str, confidence: float, bbox: list[int]) -> dict[str, Any]:
    x1, y1, x2, y2 = bbox
    return {
        "label": label,
        "confidence": confidence,
        "bbox": [x1, y1, x2, y2],
        "center": [(x1 + x2) / 2, (y1 + y2) / 2],
    }


def _clamp_detection(detection: dict[str, Any], width: int, height: int) -> dict[str, Any]:
    x1, y1, x2, y2 = detection["bbox"]
    x1 = max(0, min(width - 1, int(x1)))
    x2 = max(0, min(width - 1, int(x2)))
    y1 = max(0, min(height - 1, int(y1)))
    y2 = max(0, min(height - 1, int(y2)))
    detection["bbox"] = [x1, y1, x2, y2]
    detection["center"] = [(x1 + x2) / 2, (y1 + y2) / 2]
    return detection
