from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import schemas
from app.core.deps import get_db
from app.models import BloodType

router = APIRouter()


@router.get("/", response_model=List[schemas.BloodTypeRead])
def list_blood_types(db: Session = Depends(get_db)):
    return db.query(BloodType).all()


@router.post("/", response_model=schemas.BloodTypeRead, status_code=201)
def create_blood_type(payload: schemas.BloodTypeCreate, db: Session = Depends(get_db)):
    if db.query(BloodType).filter(BloodType.code == payload.code).first():
        raise HTTPException(status_code=409, detail="Blood type code already exists")

    blood_type = BloodType(**payload.dict())
    db.add(blood_type)
    db.commit()
    db.refresh(blood_type)
    return blood_type
