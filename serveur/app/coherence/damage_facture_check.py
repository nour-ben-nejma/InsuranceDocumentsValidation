#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app/coherence/damage_facture_check.py

Vérifie la cohérence à 3 voies entre :
1. Les dégâts déclarés (constat)
2. Les dégâts visibles (photos)
3. Les réparations facturées (facture)
"""

import ast
import re
import unicodedata
from typing import Any, Dict, List, Optional

# Liste des zones du véhicule avec leurs mots-clés associés pour le texte
VEHICLE_ZONES = {
    "Pare-chocs avant": ["pare-choc avant", "pare choc avant", "pare-chocs avant", "pc avant", "bouclier avant", "absorbeur avant"],
    "Pare-chocs arrière": ["pare-choc arriere", "pare choc arriere", "pare-chocs arriere", "pc arriere", "bouclier arriere"],
    "Aile avant gauche": ["aile avant gauche", "aile avg"],
    "Aile avant droite": ["aile avant droite", "aile avd"],
    "Aile arrière gauche": ["aile arriere gauche", "aile arg"],
    "Aile arrière droite": ["aile arriere droite", "aile ard"],
    "Portière avant gauche": ["portiere avant gauche", "porte avant gauche", "porte avg", "portiere avg"],
    "Portière avant droite": ["portiere avant droite", "porte avant droite", "porte avd", "portiere avd"],
    "Portière arrière gauche": ["portiere arriere gauche", "porte arriere gauche", "porte arg", "portiere arg"],
    "Portière arrière droite": ["portiere arriere droite", "porte arriere droite", "porte ard", "portiere ard"],
    "Capot": ["capot avant", "capot"],
    "Optique avant gauche": ["optique avant gauche", "phare avant gauche", "feu avant gauche", "phare avg", "feu avg", "projecteur gauche"],
    "Optique avant droit": ["optique avant droit", "phare avant droit", "feu avant droit", "phare avd", "feu avd", "projecteur droit"],
    "Feu arrière gauche": ["feu arriere gauche", "lanterne arriere gauche", "feu arg", "optique arriere gauche"],
    "Feu arrière droit": ["feu arriere droit", "lanterne arriere droit", "feu ard", "optique arriere droit"],
    "Pare-brise": ["pare-brise", "pare brise", "vitre avant", "vitre av"],
    "Lunette arrière": ["lunette arriere", "vitre arriere", "vitre ar"],
    "Rétroviseur gauche": ["retro gauche", "retroviseur gauche", "retro avg", "retroviseur avg"],
    "Rétroviseur droit": ["retro droit", "retroviseur droit", "retro avd", "retroviseur avd"],
    "Radiateur / Moteur": ["radiateur", "moteur", "condenseur", "traverse", "ventilateur", "mecanique"]
}

def _normalize_text(text: Any) -> str:
    if not text:
        return ""
    text = str(text).strip().lower()
    text = unicodedata.normalize("NFKD", text)
    text = re.sub(r"[^\w\s/.-]", "", text)
    return text

def parse_amount_string(val: Any) -> float:
    """Parse un montant texte ou numerique (formats tunisien/europeen/anglo-saxon)."""
    if val is None or isinstance(val, bool):
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)

    s = str(val).strip()
    s = re.sub(r"(?i)\b(tnd|dt|eur|usd)\b", "", s)
    s = s.replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    m = re.search(r"-?\d[\d.,]*", s)
    if not m:
        return 0.0
    num = m.group(0)

    if "," in num and "." in num:
        # Le dernier separateur est le separateur decimal
        if num.rfind(",") > num.rfind("."):
            num = num.replace(".", "").replace(",", ".")
        else:
            num = num.replace(",", "")
    elif "," in num:
        parts = num.split(",")
        if len(parts) > 2:
            # Plusieurs virgules : seule la derniere peut etre decimale si <= 3 chiffres
            if len(parts[-1]) in (2, 3):
                num = "".join(parts[:-1]) + "." + parts[-1]
            else:
                num = "".join(parts)
        else:
            num = num.replace(",", ".")
    elif "." in num:
        parts = num.split(".")
        if len(parts) > 2:
            if len(parts[-1]) in (2, 3):
                num = "".join(parts[:-1]) + "." + parts[-1]
            else:
                num = "".join(parts)

    try:
        return float(num)
    except ValueError:
        return 0.0


def normalize_tnd_amount(val: Any, is_line_item: bool = True) -> float:
    """
    Normalise un montant TND en corrigeant le cas frequent ou l'OCR/VLM
    supprime la virgule des millimes tunisiens (ex: '580,000' -> 580000 -> 580.0).
    """
    had_decimal_sep = isinstance(val, str) and ("," in val or "." in val)
    amount = parse_amount_string(val)
    if is_line_item and not had_decimal_sep:
        if amount >= 50000 and amount == int(amount) and int(amount) % 1000 == 0:
            amount /= 1000.0
    return amount


def _extract_price(product_str: str) -> float:
    """Tente d'extraire un prix de la ligne de facturation."""
    normalized = product_str.replace(" ", "").replace("TND", "").replace("DT", "").replace("tnd", "").replace("dt", "")
    matches = re.findall(r"(\d+[\d.,]*)", normalized)
    if not matches:
        return 0.0
    return normalize_tnd_amount(matches[-1], is_line_item=True)

def build_damage_mapping(normalized_dossier: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Construit la liste des zones avec l'état déclaré, visible, facturé pour l'interface.
    """
    mapping: List[Dict[str, Any]] = []
    
    constat = normalized_dossier.get("constat") or {}
    facture = normalized_dossier.get("facture") or {}
    photos_degats = normalized_dossier.get("photos_degats")
    
    degats_constat = _normalize_text(constat.get("degats_apparents_a"))
    choc_constat = _normalize_text(constat.get("choc_initial_a"))
    
    produits_facture = facture.get("produits") or []
    normalized_produits = []
    for p in produits_facture:
        if isinstance(p, str) and p.strip().startswith("{"):
            try:
                parsed_p = ast.literal_eval(p)
                if isinstance(parsed_p, dict):
                    p = parsed_p
            except (ValueError, SyntaxError):
                pass

        if isinstance(p, dict):
            p_name = p.get("product_name") or ""
            raw_price = p.get("total_price")
            if raw_price is None:
                raw_price = p.get("total_amount")
            if raw_price is None:
                raw_price = p.get("unit_price")
            p_price = normalize_tnd_amount(raw_price, is_line_item=True)
        else:
            p_name = str(p)
            p_price = _extract_price(p_name)
        normalized_produits.append((_normalize_text(p_name), p_price))
    
    # Extraire les pièces visibles si des photos ont été fournies
    visible_pieces = None
    if photos_degats is not None:
        visible_pieces = photos_degats.get("pieces_endommagees", [])
        # Harmoniser en une liste de chaînes
        if not isinstance(visible_pieces, list):
            visible_pieces = []
            
    for zone, keywords in VEHICLE_ZONES.items():
        # 1. Facturé (Facture)
        invoiced = False
        montant = 0.0
        for p_norm, p_price in normalized_produits:
            if any(kw in p_norm for kw in keywords):
                invoiced = True
                montant += p_price

        # 2. Visible (Photos) - None si pas de photos, sinon bool
        visible = None
        if visible_pieces is not None:
            # Recherche exacte de la zone dans la liste renvoyée par le VLM
            visible = zone in visible_pieces

        # Détermination de la cohérence de la ligne (Visuel vs Facturé uniquement)
        ok = True
        if invoiced:
            if visible is False:
                # Facturé alors que non visible sur les photos -> anomalie potentielle
                ok = False
        elif visible is True:
            # Visible sur les photos mais non facturé
            ok = False

        # On affiche la ligne dans le tableau si elle est facturée ou visible
        if invoiced or (visible is True):
            mapping.append({
                "zone": zone,
                "declared": False,
                "invoiced": invoiced,
                "visible": visible,  # bool ou None
                "montant": montant if montant > 0 else None,
                "ok": ok
            })

    return mapping

def check_damages_coherence(normalized_dossier: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Génère les anomalies de cohérence dommages (photos vs facture uniquement).
    """
    anomalies: List[Dict[str, Any]] = []
    mapping = build_damage_mapping(normalized_dossier)

    for item in mapping:
        zone = item["zone"]
        invoiced = item["invoiced"]
        visible = item["visible"]  # bool ou None

        if invoiced and visible is False:
            msg = (f"Suspicion de sur-facturation sur '{zone}' : composant facturé "
                   f"alors qu'aucun dégât n'est visible sur les photos.")
            anomalies.append({
                "rule": "surfacturation_degat_non_visible",
                "severity": "majeure",
                "message": msg,
                "detail": msg
            })
        elif visible is True and not invoiced:
            msg = (f"Dégât non facturé : un dégât sur '{zone}' est visible sur les photos "
                   f"du véhicule, mais n'apparaît pas sur la facture.")
            anomalies.append({
                "rule": "degat_visible_non_facture",
                "severity": "mineure",
                "message": msg,
                "detail": msg
            })

    return anomalies
