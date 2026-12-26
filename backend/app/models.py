from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.sql import func
from .database import Base

class Organization(Base):
    __tablename__ = "organizations"
    id = Column(Integer, primary_key=True, index=True)
    brand_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=True)
    reset_token = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class SKUCatalog(Base):
    __tablename__ = "sku_catalog"
    id = Column(Integer, primary_key=True, index=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    sku = Column(String, index=True, nullable=False)
    actual_weight_oz = Column(Float, nullable=False)
    length_in = Column(Float, default=0.0)
    width_in = Column(Float, default=0.0)
    height_in = Column(Float, default=0.0)
    contracted_pick_fee = Column(Float, default=0.0)

class RateCard(Base):
    __tablename__ = "rate_cards"
    id = Column(Integer, primary_key=True, index=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    carrier_name = Column(String, nullable=False)
    zone = Column(String, nullable=False)
    max_weight_oz = Column(Float, nullable=False)
    contracted_rate = Column(Float, nullable=False)

class AuditRun(Base):
    __tablename__ = "audit_runs"
    id = Column(Integer, primary_key=True, index=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    invoice_filename = Column(String, nullable=False)
    total_orders_checked = Column(Integer, default=0)
    total_overcharge_usd = Column(Float, default=0.0)
    status = Column(String, default="completed")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Discrepancy(Base):
    __tablename__ = "discrepancies"
    id = Column(Integer, primary_key=True, index=True)
    audit_run_id = Column(Integer, ForeignKey("audit_runs.id"), nullable=False)
    order_id = Column(String, index=True, nullable=False)
    error_type = Column(String, nullable=False)
    expected_cost = Column(Float, nullable=False)
    billed_cost = Column(Float, nullable=False)
    overcharge_amount = Column(Float, nullable=False)
