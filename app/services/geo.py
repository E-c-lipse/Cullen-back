from __future__ import annotations

from collections import defaultdict
from heapq import heappop, heappush
from math import atan2, cos, radians, sin, sqrt
from typing import Dict, Iterable, List, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Hospital, Inventory, User
from app.services.regions import get_cluster_for_hospital

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute distance over the earth's surface between two points."""
    d_lat = radians(lat2 - lat1)
    d_lon = radians(lon2 - lon1)
    lat1_rad = radians(lat1)
    lat2_rad = radians(lat2)

    a = sin(d_lat / 2) ** 2 + cos(lat1_rad) * cos(lat2_rad) * sin(d_lon / 2) ** 2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return EARTH_RADIUS_KM * c


def _build_distance_graph(hospitals: Iterable[Hospital]) -> Dict[int, List[Tuple[int, float]]]:
    hospital_list = list(hospitals)
    graph: Dict[int, List[Tuple[int, float]]] = defaultdict(list)

    for i in range(len(hospital_list)):
        source = hospital_list[i]
        for j in range(i + 1, len(hospital_list)):
            target = hospital_list[j]
            distance = haversine_km(
                source.latitude,
                source.longitude,
                target.latitude,
                target.longitude,
            )
            graph[source.id].append((target.id, distance))
            graph[target.id].append((source.id, distance))
    return graph


def _dijkstra(start: int, graph: Dict[int, List[Tuple[int, float]]]) -> Dict[int, float]:
    distances: Dict[int, float] = {node: float("inf") for node in graph}
    if start not in graph:
        graph[start] = []
        distances[start] = 0.0
    else:
        distances[start] = 0.0

    heap: List[Tuple[float, int]] = [(0.0, start)]
    visited = set()

    while heap:
        current_distance, node = heappop(heap)
        if node in visited:
            continue
        visited.add(node)

        for neighbor, weight in graph.get(node, []):
            distance = current_distance + weight
            if distance < distances.get(neighbor, float("inf")):
                distances[neighbor] = distance
                heappush(heap, (distance, neighbor))

    return distances


def find_nearest_hospitals(
    db: Session,
    user_id: int,
    blood_type_id: int,
    limit: int = 3,
    required_volume_ml: int = 0,
) -> Dict[str, object]:
    user = db.get(User, user_id)
    if not user:
        raise ValueError(f"User {user_id} not found")

    origin_hospital = db.get(Hospital, user.hospital_id)
    if not origin_hospital:
        raise ValueError(f"Hospital {user.hospital_id} not found")

    cluster_ids = get_cluster_for_hospital(db, origin_hospital.id)
    if not cluster_ids:
        cluster_ids = [hid for (hid,) in db.query(Hospital.id).all()]

    hospitals = (
        db.query(Hospital)
        .filter(Hospital.id.in_(cluster_ids))
        .all()
    )

    if not hospitals:
        return {
            "origin_hospital_id": origin_hospital.id,
            "origin_hospital_name": origin_hospital.name,
            "suggestions": [],
        }

    graph = _build_distance_graph(hospitals)
    if origin_hospital.id not in graph:
        graph[origin_hospital.id] = []
    distances = _dijkstra(origin_hospital.id, graph)

    inventory_rows = (
        db.query(Inventory.hospital_id, func.sum(Inventory.volume_ml))
        .filter(Inventory.blood_type_id == blood_type_id)
        .filter(Inventory.hospital_id.in_(cluster_ids))
        .group_by(Inventory.hospital_id)
        .all()
    )
    inventory_map: Dict[int, int] = {hospital_id: int(volume or 0) for hospital_id, volume in inventory_rows}

    results: List[Dict[str, float | int | str]] = []
    for hospital in hospitals:
        distance = distances.get(hospital.id)
        if distance is None:
            continue
        available = inventory_map.get(hospital.id, 0)
        if required_volume_ml > 0 and available < required_volume_ml:
            continue
        results.append(
            {
                "hospital_id": hospital.id,
                "hospital_name": hospital.name,
                "distance_km": round(distance, 3),
                "available_volume_ml": available,
            }
        )

    results.sort(key=lambda item: item["distance_km"])
    if limit > 0:
        results = results[:limit]

    return {
        "origin_hospital_id": origin_hospital.id,
        "origin_hospital_name": origin_hospital.name,
        "suggestions": results,
        "required_volume_ml": required_volume_ml,
    }
