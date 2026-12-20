# -*- coding: utf-8 -*-
"""
app/ocr/prompts/facture_prompts.py

Prompt d'extraction de la facture de reparation.
"""

PROMPT_FACTURE = (
    "Analyse cette facture tunisienne. Extrais les donnees reelles visibles.\n"
    "IMPORTANT sur les montants : en Tunisie, la virgule ',' est le SEPARATEUR DECIMAL "
    "(millimes), pas un separateur de milliers. Exemples : '580,000' -> 580.000, "
    "'2 920,000' -> 2920.000, '3 474,80' -> 3474.80. Utilise le point '.' dans le JSON.\n"
    "JSON uniquement (pas de fences, pas de texte) :\n"
    '{"provider_name":null,"client_name":null,"document_date":null,'
    ' "purchased_products":[{"product_name":"...","quantity":1,"unit_price":0.0,"total_price":0.0}],'
    ' "total_amount":null,"is_signed":false}\n'
    "Si une valeur est absente, mets null."
)