import os, json
import pandas as pd
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

INV_ALIASES = {
    "order #":"order_id","order_id":"order_id","orderid":"order_id","order_no":"order_id","awb":"order_id","waybill":"order_id","shipment_ref":"order_id",
    "item_sku":"sku","sku":"sku","product_sku":"sku","product_code":"sku","channel_sku":"sku",
    "billed_wt_oz":"billed_weight_oz","billed_weight_oz":"billed_weight_oz",
    "billed_wt_lbs":"billed_weight_lbs","billed_weight_lbs":"billed_weight_lbs",
    "billed_weight_g":"billed_weight_g","charged_weight_g":"billed_weight_g","billed_weight_kg":"billed_weight_kg","charged_weight":"billed_weight_kg",
    "pick_fee_charged":"pick_fee_billed","pick_fee_billed":"pick_fee_billed","fulfillment_fee":"pick_fee_billed",
    "shipping_charged":"shipping_billed","shipping_billed":"shipping_billed","freight_charge":"shipping_billed","forward_charge":"shipping_billed",
    "rto_charge":"rto_billed","rto_billed":"rto_billed","cod_fee":"cod_fee_billed","cod_charges":"cod_fee_billed",
    "order_status":"status","shipment_status":"status","status":"status",
    "dest_zone":"zone","zone":"zone","billed_zone":"zone"
}

CAT_ALIASES = {
    "item_sku":"sku","sku":"sku","product_sku":"sku","product_code":"sku",
    "actual_weight_oz":"actual_weight_oz","weight_oz":"actual_weight_oz",
    "actual_weight_g":"actual_weight_g","weight_g":"actual_weight_g","dead_weight_g":"actual_weight_g",
    "weight_kg":"actual_weight_kg","dead_weight_kg":"actual_weight_kg",
    "length_in":"length_in","width_in":"width_in","height_in":"height_in",
    "length_cm":"length_cm","width_cm":"width_cm","height_cm":"height_cm","breadth_cm":"width_cm",
    "contracted_pick_fee":"contracted_pick_fee","pick_fee":"contracted_pick_fee"
}

def ai_map(df: pd.DataFrame, targets: list[str]) -> dict:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return {}
    try:
        client = genai.Client(api_key=api_key)
        sample = df.head(3).to_dict(orient="records")
        prompt = f"Map CSV headers {list(df.columns)} (sample: {sample}) to canonical fields {targets}. Return ONLY JSON mapping original_header -> canonical_field."
        res = client.models.generate_content(model="gemini-3.1-flash-lite", contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json"))
        return json.loads(res.text)
    except Exception:
        return {}

def normalize_invoice(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [INV_ALIASES.get(c.strip().lower(), c.strip()) for c in df.columns]
    if not {"order_id", "sku"}.issubset(df.columns):
        df = df.rename(columns=ai_map(df, ["order_id","sku","billed_weight_oz","billed_weight_lbs","billed_weight_g","billed_weight_kg","pick_fee_billed","shipping_billed","rto_billed","cod_fee_billed","status","zone"]))
    if "billed_weight_lbs" in df.columns and "billed_weight_oz" not in df.columns:
        df["billed_weight_oz"] = pd.to_numeric(df["billed_weight_lbs"], errors="coerce") * 16.0
    if "billed_weight_kg" in df.columns and "billed_weight_g" not in df.columns:
        df["billed_weight_g"] = pd.to_numeric(df["billed_weight_kg"], errors="coerce") * 1000.0
    if "order_id" not in df.columns:
        df["order_id"] = [f"ROW-{i+1}" for i in range(len(df))]
    if "sku" not in df.columns:
        df["sku"] = "UNKNOWN"
    df["order_id"] = df["order_id"].astype(str).str.strip()
    df["sku"] = df["sku"].astype(str).str.strip().str.upper()
    for col in ["billed_weight_oz","billed_weight_g","pick_fee_billed","shipping_billed","rto_billed","cod_fee_billed"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    return df

def normalize_catalog(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [CAT_ALIASES.get(c.strip().lower(), c.strip()) for c in df.columns]
    if "sku" not in df.columns:
        df = df.rename(columns=ai_map(df, ["sku","actual_weight_oz","actual_weight_g","actual_weight_kg","length_in","width_in","height_in","length_cm","width_cm","height_cm","contracted_pick_fee"]))
    if "sku" not in df.columns:
        df["sku"] = "UNKNOWN"
    df["sku"] = df["sku"].astype(str).str.strip().str.upper()
    if "actual_weight_kg" in df.columns and "actual_weight_g" not in df.columns:
        df["actual_weight_g"] = pd.to_numeric(df["actual_weight_kg"], errors="coerce") * 1000.0
    for col in ["actual_weight_oz","actual_weight_g","length_in","width_in","height_in","length_cm","width_cm","height_cm","contracted_pick_fee"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    return df
