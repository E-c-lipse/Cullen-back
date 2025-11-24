from sqlalchemy.orm import Session

from app.models import BloodType, CreditTransaction, Donation, User


def calculate_donation_credits(blood_type: BloodType, volume_ml: int) -> int:
    return int(round(blood_type.value_per_ml * volume_ml))


def reward_donation(db: Session, donation: Donation, user: User | None = None, blood_type: BloodType | None = None) -> int:
    user = user or donation.user or db.get(User, donation.user_id)
    blood_type = blood_type or donation.blood_type or db.get(BloodType, donation.blood_type_id)

    if user is None or blood_type is None:
        raise ValueError("Donation must be associated with a user and blood type")

    credits = calculate_donation_credits(blood_type, donation.volume_ml)
    if user.credits is None:
        user.credits = 0
    user.credits += credits

    transaction = CreditTransaction(
        user=user,
        amount=credits,
        reason="donation",
        donation=donation,
    )
    db.add(transaction)
    return credits


def spend_credits(db: Session, user: User, amount: int, reason: str, redemption_id: int | None = None) -> None:
    if amount <= 0:
        raise ValueError("amount must be positive")

    if user.credits is None:
        user.credits = 0

    if user.credits < amount:
        raise ValueError("Insufficient credits")

    user.credits -= amount
    transaction = CreditTransaction(
        user_id=user.id,
        amount=-amount,
        reason=reason,
        redemption_id=redemption_id,
    )
    db.add(transaction)
