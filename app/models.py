from datetime import datetime

from sqlalchemy import Column, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Numeric
from sqlalchemy.orm import relationship

from app.database import Base


class Hospital(Base):
    __tablename__ = "hospitals"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    department = Column(String, nullable=False)
    latitude = Column(Numeric(20, 16), nullable=False)
    longitude = Column(Numeric(20, 16), nullable=False)

    users = relationship("User", back_populates="hospital")
    donations = relationship("Donation", back_populates="hospital")
    inventory_batches = relationship("Inventory", back_populates="hospital")
    redemptions = relationship("Redemption", back_populates="hospital")


class BloodType(Base):
    __tablename__ = "blood_types"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, nullable=False)
    label = Column(String, nullable=False)
    value_per_ml = Column(Float, nullable=False, default=1.0)

    users = relationship("User", back_populates="blood_type")
    donations = relationship("Donation", back_populates="blood_type")
    inventory_batches = relationship("Inventory", back_populates="blood_type")
    requests = relationship("Request", back_populates="blood_type")
    redemptions = relationship("Redemption", back_populates="blood_type")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    sex = Column(Enum("M", "F", name="sex_enum"), nullable=False)
    age = Column(Integer, nullable=False)
    blood_type_id = Column(Integer, ForeignKey("blood_types.id"), nullable=False)
    department = Column(String, nullable=False)
    macro_region = Column(String, nullable=False)
    credits = Column(Integer, nullable=False, default=0)
    hospital_id = Column(Integer, ForeignKey("hospitals.id"), nullable=False)

    hospital = relationship("Hospital", back_populates="users")
    blood_type = relationship("BloodType", back_populates="users")
    donations = relationship("Donation", back_populates="user")
    requests = relationship("Request", back_populates="user")
    credit_transactions = relationship("CreditTransaction", back_populates="user")
    redemptions = relationship("Redemption", back_populates="user")


class Donation(Base):
    __tablename__ = "donations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    hospital_id = Column(Integer, ForeignKey("hospitals.id"), nullable=False)
    blood_type_id = Column(Integer, ForeignKey("blood_types.id"), nullable=False)
    volume_ml = Column(Integer, nullable=False)
    donation_date = Column(Date, nullable=False)
    donor_type = Column(String, nullable=False)

    user = relationship("User", back_populates="donations")
    hospital = relationship("Hospital", back_populates="donations")
    blood_type = relationship("BloodType", back_populates="donations")
    inventory_batches = relationship("Inventory", back_populates="source_donation")
    credit_transaction = relationship("CreditTransaction", back_populates="donation", uselist=False)


class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, index=True)
    hospital_id = Column(Integer, ForeignKey("hospitals.id"), nullable=False)
    blood_type_id = Column(Integer, ForeignKey("blood_types.id"), nullable=False)
    volume_ml = Column(Integer, nullable=False)
    expires_at = Column(Date, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    source_donation_id = Column(Integer, ForeignKey("donations.id"), nullable=True)

    hospital = relationship("Hospital", back_populates="inventory_batches")
    blood_type = relationship("BloodType", back_populates="inventory_batches")
    source_donation = relationship("Donation", back_populates="inventory_batches")
    request = relationship("Request", back_populates="matched_inventory", uselist=False)
    redemptions = relationship("Redemption", back_populates="inventory")


class Request(Base):
    __tablename__ = "requests"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    blood_type_id = Column(Integer, ForeignKey("blood_types.id"), nullable=False)
    volume_ml = Column(Integer, nullable=False)
    status = Column(String, nullable=False, default="pending")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    ticket_code = Column(String, nullable=True, unique=True, index=True)
    matched_inventory_id = Column(Integer, ForeignKey("inventory.id"), nullable=True)

    user = relationship("User", back_populates="requests")
    blood_type = relationship("BloodType", back_populates="requests")
    matched_inventory = relationship("Inventory", back_populates="request")
    redemption = relationship("Redemption", back_populates="request", uselist=False)


class Redemption(Base):
    __tablename__ = "redemptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    hospital_id = Column(Integer, ForeignKey("hospitals.id"), nullable=False)
    inventory_id = Column(Integer, ForeignKey("inventory.id"), nullable=True)
    blood_type_id = Column(Integer, ForeignKey("blood_types.id"), nullable=False)
    volume_ml = Column(Integer, nullable=False)
    credits_spent = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    request_id = Column(Integer, ForeignKey("requests.id"), nullable=True)

    user = relationship("User", back_populates="redemptions")
    hospital = relationship("Hospital", back_populates="redemptions")
    inventory = relationship("Inventory", back_populates="redemptions")
    blood_type = relationship("BloodType", back_populates="redemptions")
    request = relationship("Request", back_populates="redemption")
    credit_transaction = relationship("CreditTransaction", back_populates="redemption", uselist=False)


class CreditTransaction(Base):
    __tablename__ = "credit_transactions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Integer, nullable=False)
    reason = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    donation_id = Column(Integer, ForeignKey("donations.id"), nullable=True)
    redemption_id = Column(Integer, ForeignKey("redemptions.id"), nullable=True)

    user = relationship("User", back_populates="credit_transactions")
    donation = relationship("Donation", back_populates="credit_transaction")
    redemption = relationship("Redemption", back_populates="credit_transaction")
