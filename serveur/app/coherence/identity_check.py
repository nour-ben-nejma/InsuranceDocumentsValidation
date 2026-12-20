#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app/coherence/identity_check.py

Verifie que l'identite (nom/prenom) declaree dans le constat amiable
correspond a celle de la CIN, et si disponibles, de la carte grise et
du permis de conduire. Aucun LLM : comparaison textuelle normalisee +
similarite de chaines (difflib, stdlib).
"""

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional

SIMILARITY_THRESHOLD = 0.72  # en dessous -> consideres comme des noms differents

# Plage Unicode des caracteres arabes
_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
# Caracteres latins de base (hors ponctuation/chiffres)
_LATIN_RE  = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]")


def _has_arabic(text: str) -> bool:
    return bool(_ARABIC_RE.search(text))


def _has_latin(text: str) -> bool:
    return bool(_LATIN_RE.search(text))


def _mixed_scripts(name1: Optional[str], name2: Optional[str]) -> bool:
    """
    Retourne True si l'un des noms est en arabe et l'autre en latin.
    Dans ce cas, la comparaison textuelle n'a pas de sens : le meme nom
    peut etre ecrit 'بن صالح احمد' en arabe et 'BEN Salah Ahmed' en latin.
    On ne peut pas detecter une divergence dans cette situation sans
    translitterateur dedie, donc on considere les noms comme coherents.
    """
    if not name1 or not name2:
        return False
    n1_arabic = _has_arabic(name1)
    n2_arabic = _has_arabic(name2)
    n1_latin  = _has_latin(name1)
    n2_latin  = _has_latin(name2)
    # Un nom principalement arabe vs un nom principalement latin
    if n1_arabic and not n1_latin and n2_latin and not n2_arabic:
        return True
    if n2_arabic and not n2_latin and n1_latin and not n1_arabic:
        return True
    return False


def _normalize_name(value: Optional[str]) -> str:
    if not value:
        return ""
    text = str(value).strip().lower()
    text = unicodedata.normalize("NFKD", text)
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text


def _similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_TUN_MARKERS = {"TUN", "TN", "TU"}


def normalize_immatriculation(value: Optional[str]) -> str:
    """
    Normalise une immatriculation (notamment tunisienne) pour ignorer l'ordre
    d'extraction OCR et les separateurs :
      '7182 216 TUN', '7182 TUN 216', '216 TUN 7182', '216 تونس 7182'
      -> '216-7182-TUN'
    """
    if not value:
        return ""
    text = str(value).translate(_ARABIC_DIGITS).upper().strip()
    text = text.replace("تونس", " TUN ")
    tokens = re.findall(r"[A-Z]+|\d+", text)
    if not tokens:
        return ""

    alphas = ["TUN" if t in _TUN_MARKERS else t for t in tokens if t.isalpha()]
    digits = [str(int(t)) for t in tokens if t.isdigit()]

    # Plaque tunisienne standard : 2 groupes numeriques + marqueur TUN/TU/TN (optionnel)
    if len(digits) == 2 and (not alphas or alphas == ["TUN"]):
        d1, d2 = sorted(digits, key=int)
        return f"{d1}-{d2}-TUN"

    return "".join(tokens)


def _names_match(name1: Optional[str], name2: Optional[str]) -> bool:
    # Si les deux noms sont dans des scripts differents (arabe vs latin),
    # on ne peut pas comparer : on suppose qu'ils sont coherents pour eviter
    # les faux positifs de translitteration (ex: 'بن صالح أحمد' == 'BEN Salah Ahmed').
    if _mixed_scripts(name1, name2):
        return True
    n1, n2 = _normalize_name(name1), _normalize_name(name2)
    if not n1 or not n2:
        return True  # absence de donnee -> pas de contradiction
    # Compare aussi les mots tries pour accepter l'ordre inverse Nom/Prenom <-> Prenom/Nom
    s1 = " ".join(sorted(n1.split()))
    s2 = " ".join(sorted(n2.split()))
    return max(_similarity(n1, n2), _similarity(s1, s2)) >= SIMILARITY_THRESHOLD


def check_identity_coherence(normalized_dossier: Dict[str, Any]) -> List[Dict]:
    """
    Retourne une liste d'anomalies (vide si tout coherent). Chaque anomalie :
    {"rule": ..., "severity": "mineure"|"majeure", "detail": ...}
    """
    anomalies: List[Dict] = []

    constat = normalized_dossier.get("constat") or {}
    cin = normalized_dossier.get("cin")
    permis = normalized_dossier.get("permis")
    carte_grise = normalized_dossier.get("carte_grise")

    conducteur_a_nom_complet = f"{constat.get('conducteur_a_nom') or ''} {constat.get('conducteur_a_prenom') or ''}".strip()
    assure_a = constat.get("assure_a_nom")

    # 1. Coherence conducteur (constat) <-> assure (constat)
    # Deux champs du MEME document : s'ils divergent fortement, ce n'est pas
    # forcement une erreur (le conducteur peut differer de l'assure), donc
    # severite mineure, juste a titre informatif pour l'agent.
    if conducteur_a_nom_complet and assure_a and not _names_match(conducteur_a_nom_complet, assure_a):
        msg = (f"Le conducteur declare ('{conducteur_a_nom_complet}') differe de "
               f"l'assure ('{assure_a}') dans le constat. Peut etre normal "
               f"(conducteur autorise different du proprietaire).")
        anomalies.append({
            "rule": "identite_conducteur_vs_assure",
            "severity": "mineure",
            "message": msg,
            "detail": msg,
        })

    # 2. Coherence constat <-> CIN
    if cin:
        cin_nom_complet = f"{cin.get('nom') or ''} {cin.get('prenom') or ''}".strip()
        if conducteur_a_nom_complet and cin_nom_complet and not _names_match(conducteur_a_nom_complet, cin_nom_complet):
            msg = (f"Le nom du conducteur dans le constat ('{conducteur_a_nom_complet}') "
                   f"ne correspond pas au nom sur la CIN fournie ('{cin_nom_complet}').")
            anomalies.append({
                "rule": "identite_constat_vs_cin",
                "severity": "majeure",
                "message": msg,
                "detail": msg,
            })

    # 3. Coherence constat <-> permis de conduire (si fourni)
    if permis:
        permis_nom_complet = f"{permis.get('nom') or ''} {permis.get('prenom') or ''}".strip()
        if conducteur_a_nom_complet and permis_nom_complet and not _names_match(conducteur_a_nom_complet, permis_nom_complet):
            msg = (f"Le nom du conducteur dans le constat ('{conducteur_a_nom_complet}') "
                   f"ne correspond pas au nom sur le permis de conduire fourni ('{permis_nom_complet}').")
            anomalies.append({
                "rule": "identite_constat_vs_permis",
                "severity": "majeure",
                "message": msg,
                "detail": msg,
            })

        permis_num_constat = constat.get("conducteur_a_permis")
        permis_num_carte = permis.get("numero_permis")
        if permis_num_constat and permis_num_carte:
            n1 = re.sub(r"\D", "", str(permis_num_constat))
            n2 = re.sub(r"\D", "", str(permis_num_carte))
            if n1 and n2 and n1 != n2:
                msg = (f"Le numero de permis dans le constat ('{permis_num_constat}') "
                       f"ne correspond pas au numero sur le permis fourni ('{permis_num_carte}').")
                anomalies.append({
                    "rule": "numero_permis_incoherent",
                    "severity": "majeure",
                    "message": msg,
                    "detail": msg,
                })

    # 4. Coherence immatriculation constat <-> carte grise (si fournie)
    if carte_grise:
        immat_constat = constat.get("immatriculation_a")
        immat_carte_grise = carte_grise.get("immatriculation")
        if immat_constat and immat_carte_grise:
            n1 = normalize_immatriculation(immat_constat)
            n2 = normalize_immatriculation(immat_carte_grise)
            if n1 and n2 and n1 != n2:
                msg = (f"L'immatriculation dans le constat ('{immat_constat}') "
                       f"ne correspond pas a celle de la carte grise ('{immat_carte_grise}').")
                anomalies.append({
                    "rule": "immatriculation_incoherente",
                    "severity": "majeure",
                    "message": msg,
                    "detail": msg,
                })

        nom_carte_grise = carte_grise.get("nom_prenom")
        if assure_a and nom_carte_grise and not _names_match(assure_a, nom_carte_grise):
            msg = (f"Le proprietaire sur la carte grise ('{nom_carte_grise}') differe "
                   f"de l'assure declare dans le constat ('{assure_a}'). "
                   f"Peut etre normal si le vehicule a change de mains ou si "
                   f"le conducteur n'est pas le proprietaire.")
            anomalies.append({
                "rule": "proprietaire_vehicule_incoherent",
                "severity": "mineure",
                "message": msg,
                "detail": msg,
            })

        marque_constat = constat.get("marque_type_a")
        cg_constructeur = carte_grise.get("constructeur")
        cg_type = carte_grise.get("type_commercial")
        
        if marque_constat and (cg_constructeur or cg_type):
            marque_constat_norm = _normalize_name(marque_constat)
            cg_marque_norm = _normalize_name(f"{cg_constructeur or ''} {cg_type or ''}")
            if marque_constat_norm and cg_marque_norm:
                if not (marque_constat_norm in cg_marque_norm or cg_marque_norm in marque_constat_norm or _similarity(marque_constat_norm, cg_marque_norm) >= 0.5):
                    msg = (f"La marque/type de vehicule dans le constat ('{marque_constat}') "
                           f"semble differer de la carte grise ('{cg_constructeur} {cg_type}').")
                    anomalies.append({
                        "rule": "marque_vehicule_incoherente",
                        "severity": "mineure",
                        "message": msg,
                        "detail": msg,
                    })

    # 5. Coherence CIN <-> Carte Grise
    if cin and carte_grise:
        cin_num = cin.get("numero_cin")
        cg_cin = carte_grise.get("cin_ou_mf")
        if cin_num and cg_cin:
            n1 = re.sub(r"\D", "", str(cin_num))
            n2 = re.sub(r"\D", "", str(cg_cin))
            if n1 and n2 and len(n1) == 8 and len(n2) == 8 and n1 != n2:
                msg = (f"Le numero de CIN fourni ('{cin_num}') ne correspond pas "
                       f"au numero inscrit sur la carte grise ('{cg_cin}').")
                anomalies.append({
                    "rule": "cin_carte_grise_incoherente",
                    "severity": "majeure",
                    "message": msg,
                    "detail": msg,
                })

    return anomalies