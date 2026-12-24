import pandas as pd
from sqlalchemy.orm import Session
from .. import models

def save_and_format_report(db: Session, org_id: int, filename: str, total_orders: int, discrepancies: list[dict]) -> dict:
    total_overcharge = round(sum(d["overcharge_amount"] for d in discrepancies), 2)
    audit_run = models.AuditRun(
        org_id=org_id,
        invoice_filename=filename,
        total_orders_checked=total_orders,
        total_overcharge_usd=total_overcharge,
        status="completed"
    )
    db.add(audit_run)
    db.commit()
    db.refresh(audit_run)

    for d in discrepancies:
        db.add(models.Discrepancy(
            audit_run_id=audit_run.id,
            order_id=d["order_id"],
            error_type=d["error_type"],
            expected_cost=d["expected_cost"],
            billed_cost=d["billed_cost"],
            overcharge_amount=d["overcharge_amount"]
        ))
    db.commit()

    return {
        "audit_run_id": audit_run.id,
        "invoice_filename": filename,
        "total_orders_checked": total_orders,
        "discrepancies_found": len(discrepancies),
        "total_recoverable_usd": total_overcharge,
        "details": discrepancies
    }
