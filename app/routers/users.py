from __future__ import annotations

from datetime import datetime, time

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import schemas
from app.core.deps import get_db
from app.models import Donation, Hospital, Redemption, User
from app.services.credits import calculate_donation_credits

router = APIRouter()


@router.post("/login", response_model=schemas.UserRead)
def login_user(name: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    """
    Simple login: check if user exists by name (exact match, case-insensitive)
    Returns user data if found, 404 if not found
    """
    user = db.query(User).filter(func.lower(User.name) == func.lower(name)).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return user



@router.get("/{user_id}/summary", response_model=schemas.UserSummary)
def get_user_summary(user_id: int, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    hospital = user.hospital
    total_donations = (
        db.query(func.count(Donation.id)).filter(Donation.user_id == user_id).scalar() or 0
    )
    total_redemptions = (
        db.query(func.count(Redemption.id)).filter(Redemption.user_id == user_id).scalar() or 0
    )

    return schemas.UserSummary(
        user_id=user.id,
        name=user.name,
        credits=user.credits,
        hospital_id=hospital.id if hospital else None,
        hospital_name=hospital.name if hospital else "",
        total_donations=total_donations,
        total_redemptions=total_redemptions,
    )


@router.get("/{user_id}/history", response_model=schemas.UserHistoryResponse)
def get_user_history(
    user_id: int,
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=1, le=100),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    donations = (
        db.query(Donation, Hospital)
        .join(Hospital, Hospital.id == Donation.hospital_id)
        .filter(Donation.user_id == user_id)
        .all()
    )
    redemptions = (
        db.query(Redemption, Hospital)
        .join(Hospital, Hospital.id == Redemption.hospital_id)
        .filter(Redemption.user_id == user_id)
        .all()
    )

    entries: list[schemas.HistoryEntry] = []

    for donation, hospital in donations:
        credits_change = calculate_donation_credits(donation.blood_type, donation.volume_ml)
        timestamp = datetime.combine(donation.donation_date, time.min)
        entries.append(
            schemas.HistoryEntry(
                timestamp=timestamp,
                entry_type="donation",
                hospital_name=hospital.name,
                volume_ml=donation.volume_ml,
                credits_change=credits_change,
            )
        )

    for redemption, hospital in redemptions:
        entries.append(
            schemas.HistoryEntry(
                timestamp=redemption.created_at,
                entry_type="redemption",
                hospital_name=hospital.name,
                volume_ml=redemption.volume_ml,
                credits_change=-redemption.credits_spent,
            )
        )

    entries.sort(key=lambda item: item.timestamp, reverse=True)
    entries = entries[:limit]

    return schemas.UserHistoryResponse(user_id=user.id, entries=entries)


@router.patch("/{user_id}/hospital", response_model=schemas.UserRead)
def update_user_hospital(user_id: int, payload: schemas.UserHospitalUpdate, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    hospital = db.get(Hospital, payload.hospital_id)
    if not hospital:
        raise HTTPException(status_code=404, detail="Hospital no encontrado")

    user.hospital = hospital
    db.commit()
    db.refresh(user)

    return user
