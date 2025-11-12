from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app import schemas
from app.models import Hospital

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
