from decimal import Decimal
from sqlalchemy import Boolean, Float, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Facility(Base):
    __tablename__ = "facilities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    tier: Mapped[str] = mapped_column(String(16), nullable=False)  # DH | TH | CHC | PHC
    district: Mapped[str] = mapped_column(String(80), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    storage_capacity_units: Mapped[int] = mapped_column(Integer, nullable=False)
    cold_chain_capable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    operating_days_per_week: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    users = relationship("User", back_populates="facility")


class Medicine(Base):
    __tablename__ = "medicines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    strength: Mapped[str] = mapped_column(String(64), nullable=False)
    form: Mapped[str] = mapped_column(String(64), nullable=False)
    unit_label: Mapped[str] = mapped_column(String(32), nullable=False)
    ved_class: Mapped[str] = mapped_column(String(4), nullable=False)  # V | E | D
    cold_chain_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    weight_per_unit_kg: Mapped[float] = mapped_column(Float, nullable=False)
    transfer_multiple: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    min_remaining_shelf_life_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    typical_shelf_life_days: Mapped[int] = mapped_column(Integer, default=365, nullable=False)


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    is_emergency_capable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    emergency_lead_days: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    emergency_price_premium_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class SupplierMedicine(Base):
    __tablename__ = "supplier_medicines"
    __table_args__ = (UniqueConstraint("supplier_id", "medicine_id", name="uq_supplier_medicine"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    moq_units: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    pack_multiple: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    reliability: Mapped[float] = mapped_column(Float, default=0.9, nullable=False)
    accepts_returns: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    return_min_days_before_expiry: Mapped[int] = mapped_column(Integer, default=60, nullable=False)


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    capacity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    cold_chain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cost_per_km: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_range_km: Mapped[float] = mapped_column(Float, default=250.0, nullable=False)
