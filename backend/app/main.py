import io, os, hashlib, secrets, smtplib
from email.mime.text import MIMEText
import pandas as pd
from pydantic import BaseModel
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from .database import get_db, engine
from . import models, schemas
from .engine.normalizer import normalize_invoice, normalize_catalog
from .engine.rules import run_audit_rules
from .engine.reporter import save_and_format_report

app = FastAPI(title="AuditFlow 3PL API")

@app.on_event("startup")
def ensure_auth_columns():
    try:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE organizations ADD COLUMN IF NOT EXISTS password_hash VARCHAR"))
            conn.execute(text("ALTER TABLE organizations ADD COLUMN IF NOT EXISTS reset_token VARCHAR"))
    except Exception:
        pass

def _hash_pw(pw: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), b"auditflow_salt_2026", 100000).hex()

def _send_email(to_email: str, subject: str, body: str) -> bool:
    import urllib.request, json
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    if not api_key or "auditflow.local" in to_email:
        print("EMAIL SKIPPED: Missing RESEND_API_KEY")
        return False
    try:
        payload = json.dumps({
            "from": "AuditFlow 3PL <onboarding@resend.dev>",
            "to": [to_email],
            "subject": subject,
            "text": body
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.resend.com/emails",
            data=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "AuditFlow3PL/1.0"
            }
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            print("EMAIL SENT:", resp.status, to_email)
            return resp.status in (200, 201)
    except Exception as e:
        print("EMAIL ERROR:", repr(e))
        return False

class SignupReq(BaseModel):
    brand_name: str
    email: str
    password: str

class LoginReq(BaseModel):
    email: str
    password: str

class ResetReq(BaseModel):
    email: str

class ConfirmResetReq(BaseModel):
    token: str
    new_password: str

@app.post("/auth/signup")
def signup_brand(req: SignupReq, db: Session = Depends(get_db)):
    em = req.email.strip().lower()
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    user = db.query(models.Organization).filter(models.Organization.email == em).first()
    if user and user.password_hash:
        raise HTTPException(status_code=400, detail="Account already exists. Please log in.")
    if user:
        user.brand_name = req.brand_name.strip() or user.brand_name
        user.password_hash = _hash_pw(req.password)
    else:
        user = models.Organization(brand_name=req.brand_name.strip() or em.split("@")[0], email=em, password_hash=_hash_pw(req.password))
        db.add(user)
    db.commit()
    db.refresh(user)
    _send_email(em, "Welcome to AuditFlow 3PL", f"Hi {user.brand_name},\n\nWelcome to AuditFlow 3PL! Your first full 3PL invoice audit is complimentary.\n\nBest,\nHarleen | AuditFlow 3PL")
    runs = db.query(models.AuditRun).filter(models.AuditRun.org_id == user.id).count()
    return {"id": user.id, "brand_name": user.brand_name, "email": user.email, "audits_used": runs, "free_left": max(0, 1 - runs)}

@app.post("/auth/login")
def login_brand(req: LoginReq, db: Session = Depends(get_db)):
    em = req.email.strip().lower()
    user = db.query(models.Organization).filter(models.Organization.email == em).first()
    if not user or not user.password_hash:
        raise HTTPException(status_code=404, detail="No account found. Please create an account first.")
    if user.password_hash != _hash_pw(req.password):
        raise HTTPException(status_code=401, detail="Incorrect password.")
    _send_email(em, "Welcome Back to AuditFlow 3PL", f"Hi {user.brand_name},\n\nWelcome back! A new login to your AuditFlow 3PL account was completed.\n\nBest,\nAuditFlow 3PL")
    runs = db.query(models.AuditRun).filter(models.AuditRun.org_id == user.id).count()
    return {"id": user.id, "brand_name": user.brand_name, "email": user.email, "audits_used": runs, "free_left": max(0, 1 - runs)}

@app.post("/auth/forgot-password")
def forgot_password(req: ResetReq, request: Request, db: Session = Depends(get_db)):
    em = req.email.strip().lower()
    user = db.query(models.Organization).filter(models.Organization.email == em).first()
    if not user:
        raise HTTPException(status_code=404, detail="No account registered with this email.")
    token = secrets.token_urlsafe(24)
    user.reset_token = token
    db.commit()
    link = f"{str(request.base_url).rstrip('/')}/?reset_token={token}"
    sent = _send_email(em, "Reset Your AuditFlow 3PL Password", f"Hi {user.brand_name},\n\nClick here to reset your password:\n{link}\n\nBest,\nAuditFlow 3PL")
    return {"message": "Password reset link sent to your email!" if sent else "Reset token created (add SMTP_EMAIL in Render to send inbox emails)."}

@app.post("/auth/reset-password")
def confirm_reset(req: ConfirmResetReq, db: Session = Depends(get_db)):
    if len(req.new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    user = db.query(models.Organization).filter(models.Organization.reset_token == req.token.strip()).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired reset link.")
    user.password_hash = _hash_pw(req.new_password)
    user.reset_token = None
    db.commit()
    return {"message": "Password updated! Please log in."}

@app.post("/organizations/", response_model=schemas.OrgResponse)
def create_organization(org: schemas.OrgCreate, db: Session = Depends(get_db)):
    em = org.email.strip().lower()
    existing = db.query(models.Organization).filter(models.Organization.email == em).first()
    if existing:
        return existing
    db_org = models.Organization(brand_name=org.brand_name, email=em)
    db.add(db_org)
    db.commit()
    db.refresh(db_org)
    return db_org

@app.post("/audit/{org_id}")
async def run_audit(org_id: int, catalog_file: UploadFile = File(...), invoice_file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        org = db.query(models.Organization).filter(models.Organization.id == org_id).first()
        if not org:
            raise HTTPException(status_code=404, detail="Session expired. Please log in again.")
        runs = db.query(models.AuditRun).filter(models.AuditRun.org_id == org_id).count()
        is_locked = (runs >= 1) or ("guest+" in org.email)
        cat_raw = await catalog_file.read()
        inv_raw = await invoice_file.read()
        if not cat_raw.strip() or not inv_raw.strip():
            raise HTTPException(status_code=400, detail="One of the uploaded CSV files is empty.")
        cat_df = normalize_catalog(pd.read_csv(io.BytesIO(cat_raw)))
        inv_df = normalize_invoice(pd.read_csv(io.BytesIO(inv_raw)))
        discrepancies = run_audit_rules(inv_df, cat_df)
        report = save_and_format_report(db, org_id, invoice_file.filename or "invoice.csv", len(inv_df), discrepancies)
        report["is_locked"] = is_locked
        report["audits_used"] = runs + 1
        if is_locked:
            for d in report["details"]:
                orig_oid = str(d["order_id"])
            if d.get("calculation"):
                d["calculation"] = d["calculation"].replace(orig_oid, "ORD-****")
            d["order_id"] = "ORD-**** (Pro)"
        return report
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"CSV Audit Error: {str(e)}")

@app.get("/")
def serve_ui():
    return FileResponse("../frontend/index.html")
