from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app import schemas
from app.models import Hospital
from app.services.geo import find_nearest_hospitals
from app.services.regions import build_region_clusters

router = APIRouter()


@router.get("/", response_model=List[schemas.HospitalRead])
def list_hospitals(db: Session = Depends(get_db)):
    return db.query(Hospital).all()


@router.post("/", response_model=schemas.HospitalRead, status_code=201)
def create_hospital(payload: schemas.HospitalCreate, db: Session = Depends(get_db)):
    hospital = Hospital(**payload.dict())
    db.add(hospital)
    db.commit()
    db.refresh(hospital)
    return hospital


@router.get("/regions", response_model=schemas.RegionClustersResponse)
def list_region_clusters(db: Session = Depends(get_db)):
    clusters = build_region_clusters(db)
    return schemas.RegionClustersResponse(clusters=clusters)


@router.get("/nearest", response_model=schemas.NearestHospitalsResponse)
def nearest_hospitals(
    user_id: int = Query(..., description="ID del usuario base"),
    blood_type_id: int = Query(..., description="Tipo de sangre requerido"),
    required_volume_ml: int = Query(0, ge=0, description="Volumen mínimo necesario"),
    limit: int = Query(3, ge=1, le=10, description="Cantidad de sugerencias"),
    db: Session = Depends(get_db),
):
    payload = find_nearest_hospitals(
        db,
        user_id=user_id,
        blood_type_id=blood_type_id,
        limit=limit,
        required_volume_ml=required_volume_ml,
    )
    return schemas.NearestHospitalsResponse(**payload)
