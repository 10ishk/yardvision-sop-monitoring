from src.rule_engine import (
    detect_dock_occupancy,
    detect_forklift_safety_zone_breach,
    detect_loading_activity,
    detect_queue_buildup,
    detect_restricted_zone_entry,
    detect_unattended_package,
)


ZONES = [
    {
        "zone_id": "dock_1",
        "zone_name": "Dock",
        "zone_type": "dock",
        "points": [[0, 0], [300, 0], [300, 300], [0, 300]],
    },
    {
        "zone_id": "loading_1",
        "zone_name": "Loading",
        "zone_type": "loading",
        "points": [[0, 300], [300, 300], [300, 600], [0, 600]],
    },
    {
        "zone_id": "restricted_1",
        "zone_name": "Restricted",
        "zone_type": "restricted",
        "points": [[300, 0], [600, 0], [600, 300], [300, 300]],
    },
    {
        "zone_id": "safety_1",
        "zone_name": "Safety",
        "zone_type": "safety",
        "points": [[300, 300], [600, 300], [600, 600], [300, 600]],
    },
    {
        "zone_id": "queue_1",
        "zone_name": "Queue",
        "zone_type": "queue",
        "points": [[600, 0], [900, 0], [900, 300], [600, 300]],
    },
]


def detection(label, center, confidence=0.9):
    x, y = center
    return {
        "label": label,
        "confidence": confidence,
        "bbox": [x - 10, y - 10, x + 10, y + 10],
        "center": [x, y],
    }


def test_restricted_zone_entry_creates_critical_event():
    events = detect_restricted_zone_entry([detection("person", [350, 100])], ZONES, 1, 0.0)

    assert events[0]["event_type"] == "restricted_zone_entry"
    assert events[0]["severity"] == "critical"


def test_dock_occupancy_uses_dwell_threshold():
    state = {"thresholds": {"dock_occupancy_seconds": 5}}
    first = detect_dock_occupancy([detection("truck", [120, 120])], ZONES, state, 0.0, 1)
    second = detect_dock_occupancy([detection("truck", [120, 120])], ZONES, state, 6.0, 2)

    assert first == []
    assert second[0]["event_type"] == "dock_occupancy"


def test_loading_activity_requires_person_vehicle_and_package():
    detections = [
        detection("person", [90, 390]),
        detection("truck", [120, 420]),
        detection("pallet", [160, 430]),
    ]

    events = detect_loading_activity(detections, ZONES, 1, 0.0)

    assert events[0]["event_type"] == "loading_activity"


def test_forklift_safety_zone_breach():
    events = detect_forklift_safety_zone_breach([detection("forklift", [380, 380])], ZONES, 1, 0.0)

    assert events[0]["event_type"] == "forklift_safety_breach"


def test_queue_buildup_uses_vehicle_limit_and_dwell_threshold():
    state = {"thresholds": {"queue_vehicle_limit": 2, "queue_buildup_seconds": 3}}
    detections = [
        detection("car", [650, 100]),
        detection("truck", [720, 100]),
        detection("bus", [790, 100]),
    ]

    first = detect_queue_buildup(detections, ZONES, state, 0.0, 1)
    second = detect_queue_buildup(detections, ZONES, state, 4.0, 2)

    assert first == []
    assert second[0]["event_type"] == "queue_buildup"


def test_unattended_package_uses_dwell_threshold_without_nearby_activity():
    state = {"thresholds": {"unattended_seconds": 2}}
    detections = [detection("package", [350, 100])]

    first = detect_unattended_package(detections, ZONES, state, 0.0, 1)
    second = detect_unattended_package(detections, ZONES, state, 3.0, 2)

    assert first == []
    assert second[0]["event_type"] == "unattended_package"
