from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models import Hospital
from app.services.structures import DisjointSet
from app.services.geo import haversine_km
from app.services.regions import get_cluster_for_hospital


def _collect_hospitals(db: Session, macro_region: Optional[str] = None) -> List[Hospital]:
    query = db.query(Hospital)
    if macro_region:
        cluster_ids = [
            hid
            for region, hospital_ids in get_all_clusters(db).items()
            if region == macro_region
            for hid in hospital_ids
        ]
        if not cluster_ids:
            return []
        query = query.filter(Hospital.id.in_(cluster_ids))
    return query.all()


def _generate_edges(hospitals: List[Hospital]) -> List[Tuple[int, int, float]]:
    edges: List[Tuple[int, int, float]] = []
    for i in range(len(hospitals)):
        source = hospitals[i]
        for j in range(i + 1, len(hospitals)):
            target = hospitals[j]
            distance = haversine_km(
                source.latitude,
                source.longitude,
                target.latitude,
                target.longitude,
            )
            edges.append((source.id, target.id, distance))
    edges.sort(key=lambda item: item[2])
    return edges


def get_all_clusters(db: Session) -> Dict[str, List[int]]:
    from app.services.regions import build_region_clusters

    return build_region_clusters(db)


def build_mst(
    db: Session,
    macro_region: Optional[str] = None,
) -> Dict[str, object]:
    hospitals = _collect_hospitals(db, macro_region)
    if len(hospitals) <= 1:
        return {
            "macro_region": macro_region,
            "edges": [],
            "total_distance_km": 0.0,
        }

    ds = DisjointSet()
    for hospital in hospitals:
        ds.make_set(hospital.id)

    mst_edges: List[Dict[str, object]] = []
    total_distance = 0.0

    for u, v, weight in _generate_edges(hospitals):
        if ds.find(u) != ds.find(v):
            ds.union(u, v)
            mst_edges.append(
                {
                    "from_hospital_id": u,
                    "to_hospital_id": v,
                    "distance_km": round(weight, 3),
                }
            )
            total_distance += weight
        if len(mst_edges) == len(hospitals) - 1:
            break

    return {
        "macro_region": macro_region,
        "edges": mst_edges,
        "total_distance_km": round(total_distance, 3),
    }


def mst_concept_summary() -> str:
    return (
        "El Árbol de Expansión Mínima (MST) conecta todos los hospitales minimizando la distancia total. "
        "Cada arista representa una conexión logística prioritaria para mover sangre entre hospitales, "
        "reduciendo costos y tiempos de traslado al evitar ciclos innecesarios."
    )
