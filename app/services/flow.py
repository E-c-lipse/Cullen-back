from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Hospital, Inventory, User
from app.services.regions import get_cluster_for_hospital

SOURCE = "__source__"
SINK = "__sink__"


def _add_edge(graph: Dict[str | int, List[str | int]], capacity: Dict[Tuple[str | int, str | int], int], u: str | int, v: str | int, cap: int) -> None:
    if cap <= 0:
        return
    graph.setdefault(u, []).append(v)
    graph.setdefault(v, []).append(u)
    capacity[(u, v)] = capacity.get((u, v), 0) + cap
    capacity.setdefault((v, u), 0)


def _dfs_find_path(
    graph: Dict[str | int, List[str | int]],
    capacity: Dict[Tuple[str | int, str | int], int],
    current: str | int,
    sink: str | int,
    visited: set[str | int],
) -> Tuple[List[Tuple[str | int, str | int]], int]:
    if current == sink:
        return [], float("inf")

    visited.add(current)
    for neighbor in graph.get(current, []):
        residual = capacity.get((current, neighbor), 0)
        if residual <= 0 or neighbor in visited:
            continue
        path, bottleneck = _dfs_find_path(graph, capacity, neighbor, sink, visited)
        if bottleneck > 0:
            bottleneck = min(bottleneck, residual)
            return [(current, neighbor)] + path, bottleneck

    return [], 0


def _ford_fulkerson(
    graph: Dict[str | int, List[str | int]],
    capacity: Dict[Tuple[str | int, str | int], int],
    source: str | int,
    sink: str | int,
    max_required: int,
) -> Tuple[int, Dict[Tuple[str | int, str | int], int]]:
    flow: Dict[Tuple[str | int, str | int], int] = defaultdict(int)
    total_flow = 0

    while total_flow < max_required:
        visited: set[str | int] = set()
        path, bottleneck = _dfs_find_path(graph, capacity, source, sink, visited)
        if bottleneck == 0:
            break

        bottleneck = min(bottleneck, max_required - total_flow)
        total_flow += bottleneck

        for u, v in path:
            capacity[(u, v)] -= bottleneck
            capacity[(v, u)] = capacity.get((v, u), 0) + bottleneck
            flow[(u, v)] += bottleneck
            flow[(v, u)] -= bottleneck

    return total_flow, flow


def evaluate_request_flow(
    db: Session,
    user_id: int,
    blood_type_id: int,
    required_volume_ml: int,
) -> Dict[str, object]:
    if required_volume_ml <= 0:
        raise ValueError("required_volume_ml must be positive")

    user = db.get(User, user_id)
    if not user:
        raise ValueError(f"User {user_id} not found")

    cluster_ids = get_cluster_for_hospital(db, user.hospital_id)
    if not cluster_ids:
        cluster_ids = [hid for (hid,) in db.query(Hospital.id).all()]

    inventory_rows = (
        db.query(Inventory.hospital_id, func.sum(Inventory.volume_ml))
        .filter(Inventory.blood_type_id == blood_type_id)
        .filter(Inventory.hospital_id.in_(cluster_ids))
        .group_by(Inventory.hospital_id)
        .all()
    )

    inventory_map: Dict[int, int] = {
        hospital_id: int(volume or 0) for hospital_id, volume in inventory_rows
    }

    if not inventory_map:
        return {
            "user_id": user_id,
            "blood_type_id": blood_type_id,
            "requested_volume_ml": required_volume_ml,
            "fulfilled_volume_ml": 0,
            "total_available_volume_ml": 0,
            "allocations": [],
        }

    graph: Dict[str | int, List[str | int]] = {}
    capacity: Dict[Tuple[str | int, str | int], int] = {}

    total_available = sum(inventory_map.values())
    for hospital_id, available in inventory_map.items():
        _add_edge(graph, capacity, SOURCE, hospital_id, available)
        _add_edge(graph, capacity, hospital_id, SINK, available)

    fulfilled_flow, flow_edges = _ford_fulkerson(graph, capacity, SOURCE, SINK, required_volume_ml)

    allocations: List[Dict[str, int]] = []
    for hospital_id, available in inventory_map.items():
        delivered = flow_edges.get((hospital_id, SINK), 0)
        if delivered > 0:
            allocations.append(
                {
                    "hospital_id": hospital_id,
                    "allocated_volume_ml": delivered,
                }
            )

    allocations.sort(key=lambda item: item["allocated_volume_ml"], reverse=True)

    return {
        "user_id": user_id,
        "blood_type_id": blood_type_id,
        "requested_volume_ml": required_volume_ml,
        "fulfilled_volume_ml": fulfilled_flow,
        "total_available_volume_ml": total_available,
        "allocations": allocations,
    }
