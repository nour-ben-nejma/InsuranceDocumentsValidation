#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app/ocr/pipelines/facture_pipeline.py

Pipeline d'extraction de la facture de reparation.
"""

from PIL import Image

from app.coherence.damage_facture_check import normalize_tnd_amount, parse_amount_string
from app.ocr.inference import query_qwen
from app.ocr.prompts.facture_prompts import PROMPT_FACTURE


def _rescale_total_if_inflated(total: float, ht_sum: float) -> float:
    """Corrige un total TTC gonfle x100 ou x1000 par omission de la virgule (ex: 347480 vs 2920 HT)."""
    if total <= 0 or ht_sum <= 0:
        return total
    for factor in (100.0, 1000.0):
        candidate = total / factor
        if ht_sum * 0.9 <= candidate <= ht_sum * 1.4:
            return round(candidate, 3)
    return total


def run_extraction_flow_facture(image: Image.Image) -> tuple:
    parsed, raw, _ = query_qwen(
        image, PROMPT_FACTURE, max_tokens=700, resolution_limit=768, label="facture"
    )
    fields = parsed if parsed else {}
    if "is_signed" in fields:
        val = fields["is_signed"]
        fields["is_signed"] = (
            ("oui" in str(val).lower() or "true" in str(val).lower())
            if isinstance(val, str) else bool(val)
        )

    ht_sum = 0.0
    products = fields.get("purchased_products")
    if isinstance(products, list):
        for item in products:
            if not isinstance(item, dict):
                continue
            for price_key in ("unit_price", "total_price", "total_amount"):
                if item.get(price_key) is not None:
                    item[price_key] = normalize_tnd_amount(item[price_key], is_line_item=True)
            line_total = item.get("total_price")
            if line_total is None:
                line_total = item.get("total_amount")
            if line_total is None:
                line_total = item.get("unit_price")
            if isinstance(line_total, (int, float)):
                ht_sum += float(line_total)

    if fields.get("total_amount") is not None:
        raw_total = fields["total_amount"]
        had_decimal_sep = isinstance(raw_total, str) and ("," in raw_total or "." in raw_total)
        total = parse_amount_string(raw_total)
        if not had_decimal_sep:
            total = _rescale_total_if_inflated(total, ht_sum)
        fields["total_amount"] = total

    return fields, raw