from fastapi.responses import FileResponse
import io
import pandas as pd
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from .database import get_db
from . import models, schemas
from .engine.normalizer import normalize_invoice
from .engine.rules import run_audit_rules
from .engine.reporter import save_and_format_report

app = FastAPI(title="3PL Invoice Audit SaaS API")

@app.post("/organizations/", response_model=schemas.OrgResponse)
def create_organization(org: schemas.OrgCreate, db: Session = Depends(get_db)):
    db_org = models.Organization(brand_name=org.brand_name, email=org.email)
    db.add(db_org)
    db.commit()
    db.refresh(db_org)
    return db_org

@app.post("/audit/{org_id}")
async def run_audit(org_id: int, catalog_file: UploadFile = File(...), invoice_file: UploadFile = File(...), db: Session = Depends(get_db)):
    org = db.query(models.Organization).filter(models.Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    cat_df = pd.read_csv(io.BytesIO(await catalog_file.read()))
    inv_df = pd.read_csv(io.BytesIO(await invoice_file.read()))
    clean_inv = normalize_invoice(inv_df)
    discrepancies = run_audit_rules(clean_inv, cat_df)
    return save_and_format_report(db, org_id, invoice_file.filename, len(clean_inv), discrepancies)

@app.get("/audit/{audit_run_id}")
def get_audit_report(audit_run_id: int, db: Session = Depends(get_db)):
    run = db.query(models.AuditRun).filter(models.AuditRun.id == audit_run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Audit run not found")
    items = db.query(models.Discrepancy).filter(models.Discrepancy.audit_run_id == audit_run_id).all()
    return {"audit_run_id": run.id, "filename": run.invoice_filename, "total_overcharge_usd": run.total_overcharge_usd, "discrepancies": items}

@app.get("/")
def serve_ui(): return FileResponse("../frontend/index.html")
