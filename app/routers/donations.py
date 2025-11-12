from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import schemas
from app.core.deps import get_db
from app.models import BloodType, Donation, Hospital, Inventory, User
from app.services.credits import reward_donation

router = APIRouter()


@router.post("/", response_model=schemas.DonationRead, status_code=201)
def create_donation(payload: schemas.DonationCreate, db: Session = Depends(get_db)):
    user = db.get(User, payload.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    hospital = db.get(Hospital, payload.hospital_id)
    if not hospital:
        raise HTTPException(status_code=404, detail="Hospital not found")

    blood_type = db.get(BloodType, payload.blood_type_id)
    if not blood_type:
        raise HTTPException(status_code=404, detail="Blood type not found")

    donation = Donation(**payload.dict())
    db.add(donation)
    db.flush()

    inventory = Inventory(
        hospital_id=donation.hospital_id,
        blood_type_id=donation.blood_type_id,
        volume_ml=donation.volume_ml,
        source_donation_id=donation.id,
    )
    db.add(inventory)

    reward_donation(db, donation)

    db.commit()
    db.refresh(donation)

    return donation
