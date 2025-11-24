from __future__ import annotations

from typing import Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import BloodType, Hospital, Inventory


class InventoryAdjustmentError(Exception):
    pass


def get_inventory_total(db: Session, hospital_id: int, blood_type_id: int) -> int:
    return (
        db.query(func.coalesce(func.sum(Inventory.volume_ml), 0))
        .filter(Inventory.hospital_id == hospital_id)
        .filter(Inventory.blood_type_id == blood_type_id)
        .scalar()
        or 0
    )


def adjust_inventory_total(
    db: Session,
    hospital_id: int,
    blood_type_id: int,
    delta_volume_ml: int,
) -> Tuple[Hospital, BloodType, int]:
    if delta_volume_ml == 0:
        raise InventoryAdjustmentError("El ajuste debe ser distinto de cero")

    hospital = db.get(Hospital, hospital_id)
    blood_type = db.get(BloodType, blood_type_id)

    if not hospital or not blood_type:
        raise InventoryAdjustmentError("Hospital o tipo de sangre no encontrado")

    total_volume = get_inventory_total(db, hospital_id, blood_type_id)
    new_total = total_volume + delta_volume_ml

    if new_total < 0:
        raise InventoryAdjustmentError("El inventario resultante no puede ser negativo")

    inventory_rows = (
        db.query(Inventory)
        .filter(Inventory.hospital_id == hospital_id)
        .filter(Inventory.blood_type_id == blood_type_id)
        .order_by(Inventory.created_at.asc())
        .all()
    )

    if not inventory_rows:
        if new_total > 0:
            inventory = Inventory(
                hospital=hospital,
                blood_type=blood_type,
                volume_ml=new_total,
            )
            db.add(inventory)
    else:
        primary = inventory_rows[0]
        primary.volume_ml = new_total
        for extra in inventory_rows[1:]:
            db.delete(extra)
        if new_total == 0:
            db.delete(primary)

    return hospital, blood_type, new_total
