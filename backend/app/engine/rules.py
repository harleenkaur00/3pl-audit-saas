import math
import pandas as pd

def _round_slab(val: float, slab: float) -> float:
    return math.ceil(val / slab) * slab if val > 0 else slab

def run_audit_rules(invoice_df: pd.DataFrame, catalog_df: pd.DataFrame) -> list[dict]:
    discrepancies = []
    df = invoice_df.merge(catalog_df, on="sku", how="left")

    # 1. Duplicate Order Billing (Confirmed)
    if "order_id" in df.columns:
        dups = df[df.duplicated(subset=["order_id"], keep="first")]
        for _, row in dups.iterrows():
            billed = round(float(row.get("pick_fee_billed", 0)) + float(row.get("shipping_billed", 0)), 2)
            if billed > 0:
                discrepancies.append({
                    "order_id": row["order_id"],
                    "confidence": "Confirmed",
                    "error_type": "Duplicate Order Billing",
                    "calculation": f"Order {row['order_id']} billed multiple times; duplicate charge = {billed:.2f}",
                    "expected_cost": 0.0,
                    "billed_cost": billed,
                    "overcharge_amount": billed
                })
        df = df.drop_duplicates(subset=["order_id"], keep="first")

    # 2. Pick Fee Overcharge (Confirmed when SKU matched)
    if {"pick_fee_billed", "contracted_pick_fee"}.issubset(df.columns):
        matched = df[df["contracted_pick_fee"].notna() & (df["contracted_pick_fee"] > 0)]
        pick_errs = matched[matched["pick_fee_billed"] > (matched["contracted_pick_fee"] + 0.01)]
        for _, row in pick_errs.iterrows():
            exp = round(float(row["contracted_pick_fee"]), 2)
            billed = round(float(row["pick_fee_billed"]), 2)
            diff = round(billed - exp, 2)
            discrepancies.append({
                "order_id": row["order_id"],
                "confidence": "Confirmed",
                "error_type": "Pick Fee Overcharge",
                "calculation": f"Billed {billed:.2f} vs Contracted SKU pick fee {exp:.2f} (+{diff:.2f})",
                "expected_cost": exp,
                "billed_cost": billed,
                "overcharge_amount": diff
            })

    # 3. Weight & Volumetric Slab Inflation (Supports Imperial oz/in AND Metric g/cm)
    has_imp = {"billed_weight_oz", "actual_weight_oz", "length_in", "width_in", "height_in"}.issubset(df.columns)
    has_met = {"billed_weight_g", "actual_weight_g", "length_cm", "width_cm", "height_cm"}.issubset(df.columns)
    if has_imp or has_met:
        for _, row in df.iterrows():
            if has_met and pd.notna(row.get("actual_weight_g")) and row.get("actual_weight_g", 0) > 0:
                act = float(row["actual_weight_g"])
                vol = ((float(row.get("length_cm",0)) * float(row.get("width_cm",0)) * float(row.get("height_cm",0))) / 5000.0) * 1000.0
                billed_wt = float(row.get("billed_weight_g", 0))
                allowed_slab = _round_slab(max(act, vol), 500.0)
                unit, slab_lbl = "g", "500g slab"
            elif has_imp and pd.notna(row.get("actual_weight_oz")) and row.get("actual_weight_oz", 0) > 0:
                act = float(row["actual_weight_oz"])
                vol = ((float(row.get("length_in",0)) * float(row.get("width_in",0)) * float(row.get("height_in",0))) / 139.0) * 16.0
                billed_wt = float(row.get("billed_weight_oz", 0))
                allowed_slab = _round_slab(max(act, vol), 16.0)
                unit, slab_lbl = "oz", "1lb (16oz) slab"
            else:
                continue
            if billed_wt > (allowed_slab + 0.5):
                ship_billed = round(float(row.get("shipping_billed", 0)), 2)
                billed_slabs = math.ceil(billed_wt / (500.0 if unit=="g" else 16.0))
                allowed_slabs = math.ceil(allowed_slab / (500.0 if unit=="g" else 16.0))
                ship_exp = round(ship_billed * (allowed_slabs / max(1, billed_slabs)), 2)
                overcharge = round(max(0.0, ship_billed - ship_exp), 2)
                conf = "Confirmed" if (vol > 0 and act > 0) else "Potential"
                discrepancies.append({
                    "order_id": row["order_id"],
                    "confidence": conf,
                    "error_type": f"Weight Slab Inflation ({billed_wt:.0f}{unit} vs {allowed_slab:.0f}{unit})",
                    "calculation": f"Actual {act:.1f}{unit}, Volumetric {vol:.1f}{unit} -> Applicable {slab_lbl}: {allowed_slab:.0f}{unit} ({allowed_slabs} slabs vs {billed_slabs} billed slabs)",
                    "expected_cost": ship_exp,
                    "billed_cost": ship_billed,
                    "overcharge_amount": overcharge
                })

    # 4. RTO (Return-to-Origin) Overbilling Check
    if {"status", "shipping_billed"}.issubset(df.columns):
        for _, row in df.iterrows():
            st = str(row.get("status", "")).strip().upper()
            rto_billed = float(row.get("rto_billed", 0)) if "rto_billed" in df.columns else 0.0
            cod_billed = float(row.get("cod_fee_billed", 0)) if "cod_fee_billed" in df.columns else 0.0
            fwd = float(row.get("shipping_billed", 0))
            if "RTO" in st and cod_billed > 0:
                discrepancies.append({
                    "order_id": row["order_id"],
                    "confidence": "Confirmed",
                    "error_type": "RTO COD Fee Overcharge",
                    "calculation": f"Order status is RTO; non-recoverable COD fee of {cod_billed:.2f} charged",
                    "expected_cost": 0.0,
                    "billed_cost": round(cod_billed, 2),
                    "overcharge_amount": round(cod_billed, 2)
                })
            if "RTO" in st and rto_billed > (fwd * 0.5 + 0.01) and fwd > 0:
                exp_rto = round(fwd * 0.5, 2)
                diff = round(rto_billed - exp_rto, 2)
                discrepancies.append({
                    "order_id": row["order_id"],
                    "confidence": "Potential",
                    "error_type": "RTO Freight Slab Variance",
                    "calculation": f"RTO charge {rto_billed:.2f} exceeds standard 50% forward freight ({exp_rto:.2f}) — verify rate card",
                    "expected_cost": exp_rto,
                    "billed_cost": round(rto_billed, 2),
                    "overcharge_amount": diff
                })

    return discrepancies
