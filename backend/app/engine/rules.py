import pandas as pd

def run_audit_rules(invoice_df: pd.DataFrame, catalog_df: pd.DataFrame) -> list[dict]:
    discrepancies = []
    df = invoice_df.merge(catalog_df, on="sku", how="left")

    # Rule 1: Duplicate Order Billing
    if "order_id" in df.columns:
        dups = df[df.duplicated(subset=["order_id"], keep="first")]
        for _, row in dups.iterrows():
            billed = round(float(row.get("pick_fee_billed", 0)) + float(row.get("shipping_billed", 0)), 2)
            discrepancies.append({
                "order_id": row["order_id"],
                "error_type": "Duplicate Order Billing",
                "expected_cost": 0.0,
                "billed_cost": billed,
                "overcharge_amount": billed
            })
        df = df.drop_duplicates(subset=["order_id"], keep="first")

    # Rule 2: Pick Fee Overcharge
    if {"pick_fee_billed", "contracted_pick_fee"}.issubset(df.columns):
        pick_errs = df[df["pick_fee_billed"] > df["contracted_pick_fee"]]
        for _, row in pick_errs.iterrows():
            exp = round(float(row["contracted_pick_fee"]), 2)
            billed = round(float(row["pick_fee_billed"]), 2)
            discrepancies.append({
                "order_id": row["order_id"],
                "error_type": "Pick Fee Overcharge",
                "expected_cost": exp,
                "billed_cost": billed,
                "overcharge_amount": round(billed - exp, 2)
            })

    # Rule 3: DIM / Volumetric Weight Inflation + Proportional Shipping Refund
    req_dim = {"billed_weight_oz", "actual_weight_oz", "length_in", "width_in", "height_in"}
    if req_dim.issubset(df.columns):
        dim_oz = ((df["length_in"] * df["width_in"] * df["height_in"]) / 139.0) * 16.0
        max_allowed_oz = pd.concat([df["actual_weight_oz"], dim_oz], axis=1).max(axis=1).round(2)
        wt_errs = df[df["billed_weight_oz"] > (max_allowed_oz + 0.5)]
        for idx, row in wt_errs.iterrows():
            allowed = float(max_allowed_oz.loc[idx])
            billed_wt = float(row["billed_weight_oz"])
            ship_billed = round(float(row.get("shipping_billed", 0)), 2)
            ship_exp = round(ship_billed * (allowed / billed_wt), 2) if billed_wt > 0 else ship_billed
            overcharge = round(max(0.0, ship_billed - ship_exp), 2)
            discrepancies.append({
                "order_id": row["order_id"],
                "error_type": f"Weight Inflation (Billed {billed_wt}oz vs Max {allowed}oz)",
                "expected_cost": ship_exp,
                "billed_cost": ship_billed,
                "overcharge_amount": overcharge
            })

    return discrepancies
