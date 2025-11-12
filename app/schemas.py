from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel


class HospitalBase(BaseModel):
    name: str
    department: str
    latitude: float
    longitude: float


class HospitalCreate(HospitalBase):
    pass


class HospitalRead(HospitalBase):
    id: int

    class Config:
        orm_mode = True


class BloodTypeBase(BaseModel):
    code: str
    label: str
    value_per_ml: float


class BloodTypeCreate(BloodTypeBase):
    pass


class BloodTypeRead(BloodTypeBase):
    id: int

    class Config:
        orm_mode = True


class UserBase(BaseModel):
    name: str
    sex: str
    age: int
    blood_type_id: int
    department: str
    macro_region: str
    hospital_id: int


class UserCreate(UserBase):
    pass


class UserRead(BaseModel):
    id: int
    name: str
    sex: str
    age: int
    blood_type_id: int
    department: str
    macro_region: str
    credits: int
    hospital_id: int

    class Config:
        orm_mode = True


class DonationBase(BaseModel):
    user_id: int
    hospital_id: int
    blood_type_id: int
    volume_ml: int
    donation_date: date
    donor_type: str


class DonationCreate(DonationBase):
    pass


class DonationRead(DonationBase):
    id: int

    class Config:
        orm_mode = True


class InventoryBase(BaseModel):
    hospital_id: int
    blood_type_id: int
    volume_ml: int
    expires_at: Optional[date]
    source_donation_id: Optional[int]


class InventoryCreate(InventoryBase):
    pass


class InventoryRead(InventoryBase):
    id: int
    created_at: datetime

    class Config:
        orm_mode = True


class RequestBase(BaseModel):
    user_id: int
    blood_type_id: int
    volume_ml: int


class RequestCreate(RequestBase):
    pass


class RequestRead(RequestBase):
    id: int
    status: str
    created_at: datetime
    ticket_code: Optional[str]
    matched_inventory_id: Optional[int]

    class Config:
        orm_mode = True


class RedemptionBase(BaseModel):
    user_id: int
    hospital_id: int
    inventory_id: Optional[int]
    blood_type_id: int
    volume_ml: int
    credits_spent: int
    request_id: Optional[int]


class RedemptionCreate(RedemptionBase):
    pass


class RedemptionRead(RedemptionBase):
    id: int
    created_at: datetime

    class Config:
        orm_mode = True


class CreditTransactionBase(BaseModel):
    user_id: int
    amount: int
    reason: str
    donation_id: Optional[int]
    redemption_id: Optional[int]


class CreditTransactionCreate(CreditTransactionBase):
    pass


class CreditTransactionRead(CreditTransactionBase):
    id: int
    created_at: datetime

    class Config:
        orm_mode = True


class HospitalSeed(BaseModel):
    code: str
    name: str
    department: str
    latitude: float
    longitude: float


class DonationSeed(BaseModel):
    donation_id: str
    donor_id: str
    name: str
    sex: str
    age: int
    blood_type_code: str
    volume_ml: int
    donation_date: date
    department: str
    macro_region: str
    hospital_code: str
    donor_type: str


class DatasetSeedRequest(BaseModel):
    blood_types: Optional[List[BloodTypeCreate]] = None
    hospitals: List[HospitalSeed]
    donations: List[DonationSeed]


class DatasetSeedResponse(BaseModel):
    created_blood_types: int
    created_hospitals: int
    created_users: int
    created_donations: int
    created_inventory_batches: int
