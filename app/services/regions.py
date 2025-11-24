from __future__ import annotations

from collections import defaultdict
from typing import Dict, Iterable, List, Optional

from sqlalchemy.orm import Session

from app.models import Hospital, User
from app.services.structures import DisjointSet

DEFAULT_REGION = "UNKNOWN"


def _collect_hospital_regions(db: Session) -> Dict[int, str]:
    """Infer macro regions per hospital using majority vote from associated users."""
    hospitals = {hospital.id: hospital for hospital in db.query(Hospital).all()}
    if not hospitals:
        return {}

    region_votes: Dict[int, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for hospital_id, macro_region in db.query(User.hospital_id, User.macro_region).all():
        if macro_region:
            region_votes[hospital_id][macro_region] += 1

    region_map: Dict[int, str] = {}
    for hospital_id in hospitals:
        votes = region_votes.get(hospital_id, {})
        if votes:
            region = max(votes.items(), key=lambda item: item[1])[0]
        else:
            region = DEFAULT_REGION
        region_map[hospital_id] = region

    return region_map


def build_region_clusters(db: Session) -> Dict[str, List[int]]:
    region_map = _collect_hospital_regions(db)
    if not region_map:
        return {}

    ds = DisjointSet()
    for hospital_id in region_map:
        ds.make_set(hospital_id)

    grouped: Dict[str, List[int]] = defaultdict(list)
    for hospital_id, region in region_map.items():
        grouped[region].append(hospital_id)

    for hospital_ids in grouped.values():
        for i in range(1, len(hospital_ids)):
            ds.union(hospital_ids[0], hospital_ids[i])

    clusters: Dict[str, List[int]] = {}
    for region, hospital_ids in grouped.items():
        clusters[region] = sorted(hospital_ids)

    return clusters


def get_hospital_region(db: Session, hospital_id: int) -> Optional[str]:
    region_map = _collect_hospital_regions(db)
    return region_map.get(hospital_id)


def get_cluster_for_hospital(db: Session, hospital_id: int) -> List[int]:
    clusters = build_region_clusters(db)
    for hospital_ids in clusters.values():
        if hospital_id in hospital_ids:
            return hospital_ids
    return []
