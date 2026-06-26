from src.rule_engine import assign_detection_to_zone, point_in_polygon


def test_point_in_polygon_handles_inside_outside_and_edge():
    polygon = [[0, 0], [10, 0], [10, 10], [0, 10]]

    assert point_in_polygon([5, 5], polygon)
    assert point_in_polygon([0, 5], polygon)
    assert not point_in_polygon([12, 5], polygon)


def test_assign_detection_to_zone_uses_detection_center():
    zones = [
        {
            "zone_id": "dock_1",
            "zone_name": "Dock Door 1",
            "zone_type": "dock",
            "points": [[0, 0], [100, 0], [100, 100], [0, 100]],
        }
    ]
    detection = {"label": "truck", "confidence": 0.9, "bbox": [10, 10, 40, 40], "center": [25, 25]}

    zone = assign_detection_to_zone(detection, zones)

    assert zone["zone_id"] == "dock_1"
