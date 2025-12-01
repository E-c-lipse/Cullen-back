from datetime import date, datetime
from typing import Dict, List, Literal, Optional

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
        from_attributes = True


class BloodTypeBase(BaseModel):
    code: str
    label: str
    value_per_ml: float


class BloodTypeCreate(BloodTypeBase):
    pass


class BloodTypeRead(BloodTypeBase):
    id: int

    class Config:
        from_attributes = True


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
        from_attributes = True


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
        from_attributes = True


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
        from_attributes = True


class InventorySummary(BaseModel):
    hospital_id: int
    hospital_name: str
    blood_type_id: int
    blood_type_code: str
    volume_ml: int


class UserSummary(BaseModel):
    user_id: int
    name: str
    credits: int
    hospital_id: int
    hospital_name: str
    total_donations: int
    total_redemptions: int


class HistoryEntry(BaseModel):
    timestamp: datetime
    entry_type: Literal["donation", "redemption"]
    hospital_name: str
    volume_ml: int
    credits_change: int


class UserHistoryResponse(BaseModel):
    user_id: int
    entries: List[HistoryEntry]


class UserHospitalUpdate(BaseModel):
    hospital_id: int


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
        from_attributes = True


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
        from_attributes = True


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
        from_attributes = True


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


class RegionClustersResponse(BaseModel):
    clusters: Dict[str, List[int]]


class HospitalSuggestion(BaseModel):
    hospital_id: int
    hospital_name: str
    distance_km: float
    available_volume_ml: int


class NearestHospitalsResponse(BaseModel):
    origin_hospital_id: int
    origin_hospital_name: str
    suggestions: List[HospitalSuggestion]
    required_volume_ml: int


class FlowAllocation(BaseModel):
    hospital_id: int
    allocated_volume_ml: int


class FlowEvaluationRequest(BaseModel):
    user_id: int
    blood_type_id: int
    required_volume_ml: int


class FlowEvaluationResponse(BaseModel):
    user_id: int
    blood_type_id: int
    requested_volume_ml: int
    fulfilled_volume_ml: int
    total_available_volume_ml: int
    allocations: List[FlowAllocation]


class MSTEdge(BaseModel):
    from_hospital_id: int
    to_hospital_id: int
    distance_km: float


class MSTResponse(BaseModel):
    macro_region: Optional[str]
    nodes: List[HospitalRead]
    edges: List[MSTEdge]
    total_distance_km: float


class InventoryAdjustmentRequest(BaseModel):
    hospital_id: int
    blood_type_id: int
    delta_volume_ml: int


class InventoryDeltaRequest(BaseModel):
    volume_ml: int


class RequestConfirmPayload(BaseModel):
    hospital_id: int


class RequestConfirmResponse(BaseModel):
    request: RequestRead
    redemption: RedemptionRead
    user_credits: int
