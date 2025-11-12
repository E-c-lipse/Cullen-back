from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import schemas
from app.core.deps import get_db
from app.models import BloodType, Donation, Hospital, Inventory, User
from app.services.credits import reward_donation

router = APIRouter()


DEFAULT_BLOOD_TYPE_VALUES = {
    "O-": 1.4,
    "O+": 1.0,
    "A-": 1.3,
    "A+": 1.1,
    "B-": 1.35,
    "B+": 1.15,
    "AB-": 1.5,
    "AB+": 1.25,
}

BLOOD_TYPE_LABELS = {
    "O-": "O negativo",
    "O+": "O positivo",
    "A-": "A negativo",
    "A+": "A positivo",
    "B-": "B negativo",
    "B+": "B positivo",
    "AB-": "AB negativo",
    "AB+": "AB positivo",
}


def _execute_seed(payload: schemas.DatasetSeedRequest, db: Session) -> schemas.DatasetSeedResponse:
    created_blood_types = 0
    created_hospitals = 0
    created_users = 0
    created_donations = 0
    created_inventory = 0

    # Cache existing blood types by code
    blood_type_map: Dict[str, BloodType] = {
        bt.code: bt for bt in db.query(BloodType).all()
    }

    # Optionally seed/override blood types from payload.blood_types
    if payload.blood_types:
        for bt in payload.blood_types:
            existing = blood_type_map.get(bt.code)
            if existing:
                existing.label = bt.label
                existing.value_per_ml = bt.value_per_ml
            else:
                new_bt = BloodType(**bt.dict())
                db.add(new_bt)
                blood_type_map[new_bt.code] = new_bt
                created_blood_types += 1

    # Seed hospitals and keep a mapping from provided code to model
    hospital_map: Dict[str, Hospital] = {}
    for hospital_seed in payload.hospitals:
        hospital = (
            db.query(Hospital)
            .filter(Hospital.name == hospital_seed.name)
            .one_or_none()
        )
        if not hospital:
            hospital = Hospital(
                name=hospital_seed.name,
                department=hospital_seed.department,
                latitude=hospital_seed.latitude,
                longitude=hospital_seed.longitude,
            )
            db.add(hospital)
            created_hospitals += 1
        hospital_map[hospital_seed.code] = hospital

    donor_cache: Dict[str, User] = {}
    inventory_totals: Dict[tuple[Hospital, BloodType], int] = defaultdict(int)

    for donation_seed in payload.donations:
        hospital = hospital_map.get(donation_seed.hospital_code)
        if not hospital:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown hospital code {donation_seed.hospital_code}",
            )

        blood_type = blood_type_map.get(donation_seed.blood_type_code)
        if not blood_type:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown blood type {donation_seed.blood_type_code}",
            )

        user = donor_cache.get(donation_seed.donor_id)
        if user is None:
            user = User(
                name=donation_seed.name,
                sex=donation_seed.sex,
                age=donation_seed.age,
                blood_type=blood_type,
                department=donation_seed.department,
                macro_region=donation_seed.macro_region,
                hospital=hospital,
            )
            db.add(user)
            donor_cache[donation_seed.donor_id] = user
            created_users += 1

        donation = Donation(
            user=user,
            hospital=hospital,
            blood_type=blood_type,
            volume_ml=donation_seed.volume_ml,
            donation_date=donation_seed.donation_date,
            donor_type=donation_seed.donor_type,
        )
        db.add(donation)
        created_donations += 1

        inventory_totals[(hospital, blood_type)] += donation_seed.volume_ml

        reward_donation(db, donation, user=user, blood_type=blood_type)

    for (hospital, blood_type), volume in inventory_totals.items():
        inventory = Inventory(
            hospital=hospital,
            blood_type=blood_type,
            volume_ml=volume,
        )
        db.add(inventory)
        created_inventory += 1

    db.commit()

    return schemas.DatasetSeedResponse(
        created_blood_types=created_blood_types,
        created_hospitals=created_hospitals,
        created_users=created_users,
        created_donations=created_donations,
        created_inventory_batches=created_inventory,
    )


@router.post("/dataset", response_model=schemas.DatasetSeedResponse)
def seed_dataset(payload: schemas.DatasetSeedRequest, db: Session = Depends(get_db)):
    return _execute_seed(payload, db)


def _build_blood_type_payload(codes: Iterable[str]) -> list[schemas.BloodTypeCreate]:
    unique_codes = sorted({code.strip().upper() for code in codes if code})
    blood_types: list[schemas.BloodTypeCreate] = []
    for code in unique_codes:
        blood_types.append(
            schemas.BloodTypeCreate(
                code=code,
                label=BLOOD_TYPE_LABELS.get(code, code),
                value_per_ml=DEFAULT_BLOOD_TYPE_VALUES.get(code, 1.0),
            )
        )
    return blood_types


@router.post("/excel", response_model=schemas.DatasetSeedResponse)
def seed_from_excel(
    hospitals_path: str = "hospitales.xlsx",
    donors_path: str = "donantes.xlsx",
    db: Session = Depends(get_db),
):
    hospitals_file = Path(hospitals_path)
    donors_file = Path(donors_path)

    if not hospitals_file.exists():
        raise HTTPException(status_code=404, detail=f"Hospitals file not found: {hospitals_file}")
    if not donors_file.exists():
        raise HTTPException(status_code=404, detail=f"Donors file not found: {donors_file}")

    hospitals_df = pd.read_excel(hospitals_file)
    donors_df = pd.read_excel(donors_file)

    hospital_payload = [
        schemas.HospitalSeed(
            code=str(row["hospital_internal_code"]).strip(),
            name=str(row["hospital_name"]).strip(),
            department=str(row["department"]).strip(),
            latitude=float(row["lat"]),
            longitude=float(row["lon"]),
        )
        for _, row in hospitals_df.iterrows()
    ]

    blood_type_payload = _build_blood_type_payload(donors_df["blood_type"].tolist())

    donations_payload = []
    for _, row in donors_df.iterrows():
        donation_date = pd.to_datetime(row["donation_date"]).date()
        donations_payload.append(
            schemas.DonationSeed(
                donation_id=str(row["donation_id"]).strip(),
                donor_id=str(row["donor_id"]).strip(),
                name=str(row["name"]).strip(),
                sex=str(row["sex"]).strip(),
                age=int(row["age"]),
                blood_type_code=str(row["blood_type"]).strip().upper(),
                volume_ml=int(row["volume_ml"]),
                donation_date=donation_date,
                department=str(row["department"]).strip(),
                macro_region=str(row["macro_region"]).strip(),
                hospital_code=str(row["hospital_internal_code"]).strip(),
                donor_type=str(row["donor_type"]).strip(),
            )
        )

    dataset_payload = schemas.DatasetSeedRequest(
        blood_types=blood_type_payload,
        hospitals=hospital_payload,
        donations=donations_payload,
    )

    return _execute_seed(dataset_payload, db)
