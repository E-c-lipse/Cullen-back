from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import schemas
from app.core.deps import get_db
from app.models import BloodType, Hospital, Inventory
from app.services.inventory import InventoryAdjustmentError, adjust_inventory_total

router = APIRouter()


def _apply_inventory_delta(
    db: Session,
    hospital_id: int,
    blood_type_id: int,
    delta_volume_ml: int,
) -> schemas.InventorySummary:
    try:
        hospital, blood_type, new_total = adjust_inventory_total(
            db,
            hospital_id=hospital_id,
            blood_type_id=blood_type_id,
            delta_volume_ml=delta_volume_ml,
        )
    except InventoryAdjustmentError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    db.commit()

    return schemas.InventorySummary(
        hospital_id=hospital.id,
        hospital_name=hospital.name,
        blood_type_id=blood_type.id,
        blood_type_code=blood_type.code,
        volume_ml=new_total,
    )


@router.get("/summary", response_model=List[schemas.InventorySummary])
def get_inventory_summary(
    hospital_id: int | None = Query(None, description="Filtrar por hospital"),
    blood_type_id: int | None = Query(None, description="Filtrar por tipo de sangre"),
    db: Session = Depends(get_db),
):
    query = (
        db.query(
            Inventory.hospital_id,
            Hospital.name,
            Inventory.blood_type_id,
            BloodType.code,
            func.coalesce(func.sum(Inventory.volume_ml), 0).label("volume_ml"),
        )
        .join(Hospital, Hospital.id == Inventory.hospital_id)
        .join(BloodType, BloodType.id == Inventory.blood_type_id)
        .group_by(Inventory.hospital_id, Hospital.name, Inventory.blood_type_id, BloodType.code)
    )

    if hospital_id is not None:
        query = query.filter(Inventory.hospital_id == hospital_id)
    if blood_type_id is not None:
        query = query.filter(Inventory.blood_type_id == blood_type_id)

    summaries = [
        schemas.InventorySummary(
            hospital_id=row.hospital_id,
            hospital_name=row.name,
            blood_type_id=row.blood_type_id,
            blood_type_code=row.code,
            volume_ml=int(row.volume_ml or 0),
        )
        for row in query.all()
    ]

    if hospital_id is not None and blood_type_id is not None and not summaries:
        hospital = db.get(Hospital, hospital_id)
        blood_type = db.get(BloodType, blood_type_id)
        if hospital and blood_type:
            summaries.append(
                schemas.InventorySummary(
                    hospital_id=hospital.id,
                    hospital_name=hospital.name,
                    blood_type_id=blood_type.id,
                    blood_type_code=blood_type.code,
                    volume_ml=0,
                )
            )
    return summaries


@router.patch("/adjust", response_model=schemas.InventorySummary)
def adjust_inventory(payload: schemas.InventoryAdjustmentRequest, db: Session = Depends(get_db)):
    return _apply_inventory_delta(
        db,
        hospital_id=payload.hospital_id,
        blood_type_id=payload.blood_type_id,
        delta_volume_ml=payload.delta_volume_ml,
    )


@router.patch("/{hospital_id}/{blood_type_id}/increase", response_model=schemas.InventorySummary)
def increase_inventory(
    hospital_id: int,
    blood_type_id: int,
    payload: schemas.InventoryDeltaRequest,
    db: Session = Depends(get_db),
):
    if payload.volume_ml <= 0:
        raise HTTPException(status_code=400, detail="volume_ml debe ser positivo")
    return _apply_inventory_delta(db, hospital_id, blood_type_id, payload.volume_ml)


@router.patch("/{hospital_id}/{blood_type_id}/decrease", response_model=schemas.InventorySummary)
def decrease_inventory(
    hospital_id: int,
    blood_type_id: int,
    payload: schemas.InventoryDeltaRequest,
    db: Session = Depends(get_db),
):
    if payload.volume_ml <= 0:
        raise HTTPException(status_code=400, detail="volume_ml debe ser positivo")
    return _apply_inventory_delta(db, hospital_id, blood_type_id, -payload.volume_ml)
