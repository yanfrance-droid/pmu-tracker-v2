"""Pastille de potentiel d'une course (🟢 / 🟠 / 🔴) — reprise À L'IDENTIQUE de l'appli d'origine
(`evaluer_potentiel_course` dans pmu_tracker/app.py) : mêmes critères, mêmes points, mêmes seuils.

Indicateur informatif (enjeux et lisibilité de la course), pas une probabilité.
"""
from __future__ import annotations

import json


def evaluer(c: dict) -> dict:
    score = 0
    motifs: list[str] = []
    paris = c.get("paris")
    paris = json.loads(paris) if isinstance(paris, str) else (paris or [])
    paris_upper = [str(p).upper() for p in paris]

    # 1. Événement (Quinté+ ou Pick 5)
    if c.get("quinte"):
        score += 25
        motifs.append("Événement Quinté+")
    elif any("PICK5" in p for p in paris_upper):
        score += 15
        motifs.append("Événement Pick 5")

    # 2. Taille du peloton
    nb = c.get("nb_partants") or 0
    if nb >= 14:
        score += 25
        motifs.append(f"{nb} partants (peloton étoffé)")
    elif nb >= 12:
        score += 20
        motifs.append(f"{nb} partants")
    elif nb >= 10:
        score += 15
        motifs.append(f"{nb} partants")
    elif nb >= 8:
        score += 8
        motifs.append(f"{nb} partants")
    else:
        motifs.append(f"{nb} partants (peloton réduit)")

    # 3. Allocation
    alloc = c.get("allocation") or 0
    a_txt = f"allocation {alloc:,} €".replace(",", " ")
    if alloc >= 50000:
        score += 20
        motifs.append(a_txt)
    elif alloc >= 28000:
        score += 14
        motifs.append(a_txt)
    elif alloc >= 18000:
        score += 8
    else:
        score += 2

    # 4. Richesse de l'offre de paris
    nb_paris = len(paris)
    score += 15 if nb_paris >= 16 else 10 if nb_paris >= 13 else 3

    # 5. Stabilité de la discipline
    disc = str(c.get("discipline") or "").upper()
    score += {"ATTELE": 15, "PLAT": 15, "MONTE": 10, "HAIE": 6, "STEEPLECHASE": 6, "CROSS": 6}.get(disc, 8)

    if score >= 65:
        voyant, label = "🟢", "Haut potentiel"
    elif score >= 40:
        voyant, label = "🟠", "Potentiel intermédiaire"
    else:
        voyant, label = "🔴", "Faible potentiel"
    return {"score": score, "voyant": voyant, "label": label,
            "motifs": ", ".join(motifs[:3]) if motifs else "Données standards"}
