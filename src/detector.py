"""Object detection wrapper with YOLO and simulation fallback support."""

from __future__ import annotations

from typing import Any

from src.simulation import generate_synthetic_detections


YOLO_CLASS_MAP = {
    "person": "person",
    "car": "car",
    "truck": "truck",
    "bus": "bus",
    "backpack": "package",
    "suitcase": "package",
    "handbag": "package",
    "box": "package",
}


class ObjectDetector:
    def __init__(
        self,
        model_name: str = "yolov8n.pt",
        confidence_threshold: float = 0.45,
        simulation_mode: bool = False,
    ) -> None:
        self.model_name = model_name
        self.confidence_threshold = confidence_threshold
        self.simulation_mode = simulation_mode
        self.model: Any | None = None
        self.model_load_error: str | None = None

        if not simulation_mode:
            self._load_model()

    def detect(self, frame: Any, frame_number: int = 0) -> list[dict[str, Any]]:
        if self.simulation_mode or self.model is None:
            height, width = frame.shape[:2]
            return [
                d
                for d in generate_synthetic_detections(frame_number, width=width, height=height)
                if d["confidence"] >= self.confidence_threshold
            ]

        results = self.model(frame, verbose=False)
        detections: list[dict[str, Any]] = []
        for result in results:
            names = getattr(result, "names", {})
            boxes = getattr(result, "boxes", None)
            if boxes is None:
                continue
            for box in boxes:
                confidence = float(box.conf[0])
                if confidence < self.confidence_threshold:
                    continue
                class_id = int(box.cls[0])
                raw_label = str(names.get(class_id, class_id))
                label = YOLO_CLASS_MAP.get(raw_label)
                if label is None:
                    continue
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                detections.append(
                    {
                        "label": label,
                        "confidence": round(confidence, 3),
                        "bbox": [x1, y1, x2, y2],
                        "center": [(x1 + x2) / 2, (y1 + y2) / 2],
                    }
                )
        return detections

    def _load_model(self) -> None:
        try:
            from ultralytics import YOLO

            self.model = YOLO(self.model_name)
        except Exception as exc:
            self.model = None
            self.simulation_mode = True
            self.model_load_error = str(exc)
