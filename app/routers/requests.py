from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import schemas
from app.core.deps import get_db
from app.models import BloodType, Hospital, Redemption, Request, User
from app.services.credits import calculate_donation_credits, spend_credits
from app.services.flow import evaluate_request_flow
from app.services.inventory import InventoryAdjustmentError, adjust_inventory_total
from app.services.mst import build_mst

router = APIRouter()


@router.post("/", response_model=schemas.RequestRead, status_code=201)
def create_request(payload: schemas.RequestCreate, db: Session = Depends(get_db)):
    if payload.volume_ml <= 0:
        raise HTTPException(status_code=400, detail="El volumen debe ser positivo")

    user = db.get(User, payload.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    blood_type = db.get(BloodType, payload.blood_type_id)
    if not blood_type:
        raise HTTPException(status_code=404, detail="Tipo de sangre no encontrado")

    request = Request(
        user=user,
        blood_type=blood_type,
        volume_ml=payload.volume_ml,
        status="pending",
        ticket_code=uuid4().hex[:10].upper(),
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    return request


@router.post("/evaluate", response_model=schemas.FlowEvaluationResponse)
def evaluate_flow(payload: schemas.FlowEvaluationRequest, db: Session = Depends(get_db)):
    result = evaluate_request_flow(
        db,
        user_id=payload.user_id,
        blood_type_id=payload.blood_type_id,
        required_volume_ml=payload.required_volume_ml,
    )
    return schemas.FlowEvaluationResponse(**result)


@router.post("/{request_id}/confirm", response_model=schemas.RequestConfirmResponse)
def confirm_request(
    request_id: int,
    payload: schemas.RequestConfirmPayload,
    db: Session = Depends(get_db),
):
    request = db.get(Request, request_id)
    if not request:
        raise HTTPException(status_code=404, detail="Solicitud no encontrada")
    if request.status != "pending":
        raise HTTPException(status_code=400, detail="La solicitud ya fue procesada")

    hospital = db.get(Hospital, payload.hospital_id)
    if not hospital:
        raise HTTPException(status_code=404, detail="Hospital no encontrado")

    user = request.user or db.get(User, request.user_id)
    blood_type = request.blood_type or db.get(BloodType, request.blood_type_id)
    if not user or not blood_type:
        raise HTTPException(status_code=400, detail="Datos incompletos en la solicitud")

    cost = calculate_donation_credits(blood_type, request.volume_ml)

    try:
        adjust_inventory_total(
            db,
            hospital_id=hospital.id,
            blood_type_id=blood_type.id,
            delta_volume_ml=-request.volume_ml,
        )
    except InventoryAdjustmentError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))

    redemption = Redemption(
        user=user,
        hospital=hospital,
        blood_type=blood_type,
        volume_ml=request.volume_ml,
        credits_spent=cost,
        request=request,
    )
    db.add(redemption)
    db.flush()

    try:
        spend_credits(db, user, cost, reason="redemption", redemption_id=redemption.id)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))

    request.status = "fulfilled"

    db.commit()
    db.refresh(request)
    db.refresh(redemption)
    db.refresh(user)

    return schemas.RequestConfirmResponse(
        request=request,
        redemption=redemption,
        user_credits=user.credits,
    )


@router.get("/mst", response_model=schemas.MSTResponse)
def get_mst(
    macro_region: str | None = Query(None, description="Filtra por macro-región"),
    db: Session = Depends(get_db),
):
    payload = build_mst(db, macro_region=macro_region)
    payload["nodes"] = [schemas.HospitalRead.model_validate(node) for node in payload["nodes"]]
    return schemas.MSTResponse(**payload)
