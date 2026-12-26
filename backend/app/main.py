import io
import pandas as pd
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from .database import get_db
from . import models, schemas
from .engine.normalizer import normalize_invoice, normalize_catalog
from .engine.rules import run_audit_rules
from .engine.reporter import save_and_format_report

app = FastAPI(title="AuditFlow 3PL API")

def _read_csv_safe(raw: bytes, label: str) -> pd.DataFrame:
    if not raw or not raw.strip():
        raise HTTPException(status_code=400, detail=f"{label} is empty. Please upload a valid non-empty CSV file.")
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not parse {label}. Ensure it is a valid UTF-8 comma-separated CSV ({str(e)[:80]}).")
    if df.empty or len(df.columns) < 2:
        raise HTTPException(status_code=400, detail=f"{label} has too few columns or zero data rows.")
    return df

@app.post("/organizations/", response_model=schemas.OrgResponse)
def create_organization(org: schemas.OrgCreate, db: Session = Depends(get_db)):
    clean_email = org.email.strip().lower()
    existing = db.query(models.Organization).filter(models.Organization.email == clean_email).first()
    if existing:
        return existing
    db_org = models.Organization(brand_name=org.brand_name, email=clean_email)
    db.add(db_org)
    db.commit()
    db.refresh(db_org)
    return db_org

@app.post("/auth/login")
def login_or_register(org: schemas.OrgCreate, db: Session = Depends(get_db)):
    clean_email = org.email.strip().lower()
    user = db.query(models.Organization).filter(models.Organization.email == clean_email).first()
    if not user:
        user = models.Organization(brand_name=org.brand_name.strip() or clean_email.split("@")[0], email=clean_email)
        db.add(user)
        db.commit()
        db.refresh(user)
    elif org.brand_name.strip() and org.brand_name.strip() != "Brand":
        user.brand_name = org.brand_name.strip()
        db.commit()
    past_runs = db.query(models.AuditRun).filter(models.AuditRun.org_id == user.id).count()
    return {"id": user.id, "brand_name": user.brand_name, "email": user.email, "audits_used": past_runs, "free_left": max(0, 1 - past_runs)}

@app.post("/audit/{org_id}")
async def run_audit(org_id: int, catalog_file: UploadFile = File(...), invoice_file: UploadFile = File(...), db: Session = Depends(get_db)):
    org = db.query(models.Organization).filter(models.Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    past_runs = db.query(models.AuditRun).filter(models.AuditRun.org_id == org_id).count()
    is_demo = "demo+" in org.email
    is_locked = (past_runs >= 1) and (not is_demo)
    cat_df = normalize_catalog(_read_csv_safe(await catalog_file.read(), "SKU Master Catalog"))
    inv_df = normalize_invoice(_read_csv_safe(await invoice_file.read(), "3PL Invoice CSV"))
    discrepancies = run_audit_rules(inv_df, cat_df)
    report = save_and_format_report(db, org_id, invoice_file.filename, len(inv_df), discrepancies)
    report["is_locked"] = is_locked
    report["audits_used"] = past_runs + 1
    if is_locked:
        for d in report["details"]:
            d["order_id"] = "ORD-** (Pro)"
    return report

@app.get("/")
def serve_ui():
    return FileResponse("../frontend/index.html")
