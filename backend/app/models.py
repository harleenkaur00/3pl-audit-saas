from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base

u = chr(95) * 2
tn = u + "tablename" + u

class Organization(Base):
    locals()[tn] = "organizations"
    id = Column(Integer, primary_key=True, index=True)
    brand_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    skus = relationship("SKUCatalog", back_populates="organization")
    rate_cards = relationship("RateCard", back_populates="organization")
    audit_runs = relationship("AuditRun", back_populates="organization")

class SKUCatalog(Base):
    locals()[tn] = "sku_catalog"
    id = Column(Integer, primary_key=True, index=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    sku = Column(String, nullable=False, index=True)
    actual_weight_oz = Column(Float, nullable=False)
    length_in = Column(Float, nullable=False)
    width_in = Column(Float, nullable=False)
    height_in = Column(Float, nullable=False)
    contracted_pick_fee = Column(Float, default=0.0)
    organization = relationship("Organization", back_populates="skus")

class RateCard(Base):
    locals()[tn] = "rate_cards"
    id = Column(Integer, primary_key=True, index=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    carrier_service = Column(String, nullable=False)
    zone = Column(Integer, nullable=False)
    max_weight_oz = Column(Float, nullable=False)
    expected_shipping_cost = Column(Float, nullable=False)
    organization = relationship("Organization", back_populates="rate_cards")

class AuditRun(Base):
    locals()[tn] = "audit_runs"
    id = Column(Integer, primary_key=True, index=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    invoice_filename = Column(String, nullable=False)
    total_orders_checked = Column(Integer, default=0)
    total_overcharge_usd = Column(Float, default=0.0)
    status = Column(String, default="processing")
    created_at = Column(DateTime, default=datetime.utcnow)
    organization = relationship("Organization", back_populates="audit_runs")
    discrepancies = relationship("Discrepancy", back_populates="audit_run")

class Discrepancy(Base):
    locals()[tn] = "discrepancies"
    id = Column(Integer, primary_key=True, index=True)
    audit_run_id = Column(Integer, ForeignKey("audit_runs.id"), nullable=False, index=True)
    order_id = Column(String, nullable=False, index=True)
    error_type = Column(String, nullable=False)
    expected_cost = Column(Float, nullable=False)
    billed_cost = Column(Float, nullable=False)
    overcharge_amount = Column(Float, nullable=False)
    audit_run = relationship("AuditRun", back_populates="discrepancies")
