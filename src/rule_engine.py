"""SOP rule evaluation for object detections and configured ROI zones."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any


VEHICLE_LABELS = {"truck", "car", "bus"}
PACKAGE_LABELS = {"pallet", "package", "box"}


@dataclass(frozen=True)
class RuleThresholds:
    dock_occupancy_seconds: float = 30.0
    queue_vehicle_limit: int = 2
    queue_buildup_seconds: float = 15.0
    unattended_seconds: float = 30.0
    event_cooldown_seconds: float = 10.0


def point_in_polygon(point: tuple[float, float] | list[float], polygon: list[list[float]]) -> bool:
    """Return True when a point is inside or on the edge of a polygon."""
    x, y = float(point[0]), float(point[1])
    inside = False
    n = len(polygon)
    if n < 3:
        return False

    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]

        if _point_on_segment(x, y, float(x1), float(y1), float(x2), float(y2)):
            return True

        intersects = (float(y1) > y) != (float(y2) > y)
        if intersects:
            x_intersection = (float(x2) - float(x1)) * (y - float(y1)) / (float(y2) - float(y1)) + float(x1)
            if x <= x_intersection:
                inside = not inside
    return inside


def assign_detection_to_zone(detection: dict[str, Any], zones: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Assign a detection to the first ROI zone containing its center point."""
    center = detection.get("center")
    if not center:
        return None
    for zone in zones:
        if point_in_polygon(center, zone.get("points", [])):
            return zone
    return None


def enrich_detections_with_zones(
    detections: list[dict[str, Any]], zones: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    enriched = []
    for detection in detections:
        item = dict(detection)
        item["zone"] = assign_detection_to_zone(item, zones)
        enriched.append(item)
    return enriched


def detect_restricted_zone_entry(
    detections: list[dict[str, Any]],
    zones: list[dict[str, Any]],
    frame_number: int,
    timestamp: float,
    state: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    events = []
    for detection in enrich_detections_with_zones(detections, zones):
        zone = detection.get("zone")
        if detection["label"] in {"person", "forklift"} and zone and zone.get("zone_type") == "restricted":
            event = _build_event(
                event_type="restricted_zone_entry",
                severity="critical",
                zone=zone,
                detections=[detection],
                frame_number=frame_number,
                timestamp=timestamp,
                message=f"{detection['label'].title()} entered {zone['zone_name']}",
            )
            if _cooldown_allows(state, event, timestamp):
                events.append(event)
    return events


def detect_dock_occupancy(
    detections: list[dict[str, Any]],
    zones: list[dict[str, Any]],
    state: dict[str, Any],
    timestamp: float,
    frame_number: int = 0,
) -> list[dict[str, Any]]:
    thresholds = _thresholds_from_state(state)
    dock_state = state.setdefault("dock_occupancy", {})
    occupied_zones = set()
    events = []

    for detection in enrich_detections_with_zones(detections, zones):
        zone = detection.get("zone")
        if detection["label"] == "truck" and zone and zone.get("zone_type") == "dock":
            zone_id = zone["zone_id"]
            occupied_zones.add(zone_id)
            tracker = dock_state.setdefault(zone_id, {"first_seen": timestamp, "alerted": False})
            duration = timestamp - float(tracker["first_seen"])
            if duration >= thresholds.dock_occupancy_seconds and not tracker["alerted"]:
                tracker["alerted"] = True
                events.append(
                    _build_event(
                        event_type="dock_occupancy",
                        severity="warning",
                        zone=zone,
                        detections=[detection],
                        frame_number=frame_number,
                        timestamp=timestamp,
                        message=f"Truck occupied {zone['zone_name']} for {duration:.0f} seconds",
                    )
                )

    for zone_id in list(dock_state):
        if zone_id not in occupied_zones:
            dock_state.pop(zone_id, None)
    return events


def detect_loading_activity(
    detections: list[dict[str, Any]],
    zones: list[dict[str, Any]],
    frame_number: int,
    timestamp: float,
    state: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    grouped = _detections_by_zone(enrich_detections_with_zones(detections, zones), {"loading", "dock"})
    events = []
    for zone_id, payload in grouped.items():
        labels = {d["label"] for d in payload["detections"]}
        if "person" in labels and labels.intersection(VEHICLE_LABELS) and labels.intersection(PACKAGE_LABELS):
            event = _build_event(
                event_type="loading_activity",
                severity="info",
                zone=payload["zone"],
                detections=payload["detections"],
                frame_number=frame_number,
                timestamp=timestamp,
                message=f"Loading activity detected in {payload['zone']['zone_name']}",
            )
            if _cooldown_allows(state, event, timestamp):
                events.append(event)
    return events


def detect_forklift_safety_zone_breach(
    detections: list[dict[str, Any]],
    zones: list[dict[str, Any]],
    frame_number: int,
    timestamp: float,
    state: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    events = []
    for detection in enrich_detections_with_zones(detections, zones):
        zone = detection.get("zone")
        if detection["label"] == "forklift" and zone and zone.get("zone_type") == "safety":
            event = _build_event(
                event_type="forklift_safety_breach",
                severity="critical",
                zone=zone,
                detections=[detection],
                frame_number=frame_number,
                timestamp=timestamp,
                message=f"Forklift entered {zone['zone_name']}",
            )
            if _cooldown_allows(state, event, timestamp):
                events.append(event)
    return events


def detect_queue_buildup(
    detections: list[dict[str, Any]],
    zones: list[dict[str, Any]],
    state: dict[str, Any],
    timestamp: float,
    frame_number: int = 0,
) -> list[dict[str, Any]]:
    thresholds = _thresholds_from_state(state)
    queue_state = state.setdefault("queue_buildup", {})
    grouped = _detections_by_zone(enrich_detections_with_zones(detections, zones), {"queue"})
    active = set()
    events = []

    for zone_id, payload in grouped.items():
        vehicles = [d for d in payload["detections"] if d["label"] in VEHICLE_LABELS]
        if len(vehicles) <= thresholds.queue_vehicle_limit:
            queue_state.pop(zone_id, None)
            continue

        active.add(zone_id)
        tracker = queue_state.setdefault(zone_id, {"first_seen": timestamp, "alerted": False})
        duration = timestamp - float(tracker["first_seen"])
        if duration >= thresholds.queue_buildup_seconds and not tracker["alerted"]:
            tracker["alerted"] = True
            events.append(
                _build_event(
                    event_type="queue_buildup",
                    severity="warning",
                    zone=payload["zone"],
                    detections=vehicles,
                    frame_number=frame_number,
                    timestamp=timestamp,
                    message=f"{len(vehicles)} vehicles queued in {payload['zone']['zone_name']}",
                )
            )

    for zone_id in list(queue_state):
        if zone_id not in active:
            queue_state.pop(zone_id, None)
    return events


def detect_unattended_package(
    detections: list[dict[str, Any]],
    zones: list[dict[str, Any]],
    state: dict[str, Any],
    timestamp: float,
    frame_number: int = 0,
) -> list[dict[str, Any]]:
    thresholds = _thresholds_from_state(state)
    unattended_state = state.setdefault("unattended", {})
    enriched = enrich_detections_with_zones(detections, zones)
    packages = [d for d in enriched if d["label"] in PACKAGE_LABELS and d.get("zone")]
    people_or_vehicles = [
        d for d in enriched if d["label"] == "person" or d["label"] in VEHICLE_LABELS or d["label"] == "forklift"
    ]
    active_keys = set()
    events = []

    for detection in packages:
        zone = detection["zone"]
        bbox = detection.get("bbox", [0, 0, 0, 0])
        key = f"{zone['zone_id']}:{detection['label']}:{round(float(bbox[0]) / 50)}:{round(float(bbox[1]) / 50)}"
        active_keys.add(key)
        nearby_activity = any(_same_zone(detection, other) for other in people_or_vehicles)
        if nearby_activity:
            unattended_state.pop(key, None)
            continue

        tracker = unattended_state.setdefault(key, {"first_seen": timestamp, "alerted": False})
        duration = timestamp - float(tracker["first_seen"])
        if duration >= thresholds.unattended_seconds and not tracker["alerted"]:
            tracker["alerted"] = True
            events.append(
                _build_event(
                    event_type="unattended_package",
                    severity="warning",
                    zone=zone,
                    detections=[detection],
                    frame_number=frame_number,
                    timestamp=timestamp,
                    message=f"{detection['label'].title()} unattended in {zone['zone_name']} for {duration:.0f} seconds",
                )
            )

    for key in list(unattended_state):
        if key not in active_keys:
            unattended_state.pop(key, None)
    return events


def evaluate_sop_rules(
    detections: list[dict[str, Any]],
    zones: list[dict[str, Any]],
    state: dict[str, Any],
    frame_number: int,
    timestamp: float,
) -> list[dict[str, Any]]:
    events = []
    events.extend(detect_restricted_zone_entry(detections, zones, frame_number, timestamp, state))
    events.extend(detect_dock_occupancy(detections, zones, state, timestamp, frame_number))
    events.extend(detect_loading_activity(detections, zones, frame_number, timestamp, state))
    events.extend(detect_forklift_safety_zone_breach(detections, zones, frame_number, timestamp, state))
    events.extend(detect_queue_buildup(detections, zones, state, timestamp, frame_number))
    events.extend(detect_unattended_package(detections, zones, state, timestamp, frame_number))
    return [generate_alert(event) for event in events]


def generate_alert(event: dict[str, Any]) -> dict[str, Any]:
    event = dict(event)
    event.setdefault("alert_message", f"{event['event_type']} detected")
    event.setdefault("severity", "info")
    return event


def _build_event(
    event_type: str,
    severity: str,
    zone: dict[str, Any],
    detections: list[dict[str, Any]],
    frame_number: int,
    timestamp: float,
    message: str,
) -> dict[str, Any]:
    confidence_values = [float(d.get("confidence", 0.0)) for d in detections]
    confidence = max(confidence_values) if confidence_values else 0.0
    return {
        "video_source": "unknown",
        "frame_number": frame_number,
        "timestamp": timestamp,
        "event_type": event_type,
        "severity": severity,
        "zone_id": zone.get("zone_id"),
        "zone_name": zone.get("zone_name"),
        "detected_objects": [d["label"] for d in detections],
        "confidence_score": round(confidence, 3),
        "alert_message": message,
        "evidence_image_path": None,
    }


def _point_on_segment(x: float, y: float, x1: float, y1: float, x2: float, y2: float) -> bool:
    cross = (y - y1) * (x2 - x1) - (x - x1) * (y2 - y1)
    if abs(cross) > 1e-9:
        return False
    return min(x1, x2) - 1e-9 <= x <= max(x1, x2) + 1e-9 and min(y1, y2) - 1e-9 <= y <= max(y1, y2) + 1e-9


def _thresholds_from_state(state: dict[str, Any]) -> RuleThresholds:
    raw = state.get("thresholds", {})
    return RuleThresholds(
        dock_occupancy_seconds=float(raw.get("dock_occupancy_seconds", RuleThresholds.dock_occupancy_seconds)),
        queue_vehicle_limit=int(raw.get("queue_vehicle_limit", RuleThresholds.queue_vehicle_limit)),
        queue_buildup_seconds=float(raw.get("queue_buildup_seconds", RuleThresholds.queue_buildup_seconds)),
        unattended_seconds=float(raw.get("unattended_seconds", RuleThresholds.unattended_seconds)),
        event_cooldown_seconds=float(raw.get("event_cooldown_seconds", RuleThresholds.event_cooldown_seconds)),
    )


def _detections_by_zone(
    detections: list[dict[str, Any]], zone_types: set[str]
) -> dict[str, dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for detection in detections:
        zone = detection.get("zone")
        if not zone or zone.get("zone_type") not in zone_types:
            continue
        payload = grouped.setdefault(zone["zone_id"], {"zone": zone, "detections": []})
        payload["detections"].append(detection)
    return grouped


def _same_zone(first: dict[str, Any], second: dict[str, Any]) -> bool:
    first_zone = first.get("zone") or {}
    second_zone = second.get("zone") or {}
    return first_zone.get("zone_id") == second_zone.get("zone_id")


def _cooldown_allows(state: dict[str, Any] | None, event: dict[str, Any], timestamp: float) -> bool:
    if state is None:
        return True
    thresholds = _thresholds_from_state(state)
    cooldowns: dict[str, float] = state.setdefault("event_cooldowns", {})
    key = f"{event['event_type']}:{event.get('zone_id')}:{','.join(sorted(event.get('detected_objects', [])))}"
    last_seen = cooldowns.get(key)
    if last_seen is not None and timestamp - last_seen < thresholds.event_cooldown_seconds:
        return False
    cooldowns[key] = timestamp
    return True
