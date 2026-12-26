"""Rôles des chevaux, difficulté de la course et sélections par type de pari.

Reprend les fonctions de l'appli d'origine (`generer_strategies_jeux` et les rôles du score, pmu_service.py) :
mêmes rôles, même règle de difficulté 🟢/🟡/🔴, mêmes tailles de sélection. Différence voulue : le classement
et les rôles reposent sur les probabilités de la v2 (modèle validé, sinon marché) au lieu de l'ancien score,
moins juste que le favori (voir l'audit). Seuils calibrés pour garder la même lecture que l'origine
(sur 2 514 courses : 22 % 🟢 / 73 % 🟡 / 5 % 🔴, contre 24 / 71 / 5 avec l'ancienne appli).
"""
from __future__ import annotations

from math import comb
from typing import Optional

import numpy as np

from . import arrivees

SEUIL_BASE = 0.23
SEUIL_CHALLENGER = 0.12
SEUIL_REGULIER = 0.05


def role(r: dict) -> str:
    p, cote = r.get("proba") or 0.0, r.get("cote") or 20.0
    soutenu = (r.get("evolution_pct") or 0) <= -10                 # cote en baisse depuis la cote de référence
    avis_pos = (r.get("avis") or "") == "POSITIF"
    if p >= SEUIL_BASE:
        return "🛡️ Base solide"
    if p >= SEUIL_CHALLENGER:
        return "⚡ Challenger"
    if p >= SEUIL_REGULIER:
        if cote >= 8.5 and (soutenu or avis_pos or (r.get("p_place") or 0) >= 0.25):
            return "💣 Outsider spéculatif"
        return "📋 Chance régulière"
    if cote >= 18 and (r.get("ferrure") == "D4" or avis_pos):
        return "🎲 Coup de poker"
    return "📉 Second choix"


def difficulte(classes: list[dict]) -> dict:
    """Même règle que l'origine : ≥ 2 bases et favori ≤ 3,8 → lisible ; ≥ 1 base ou ≥ 3 challengers → disputée."""
    bases = sum("Base" in r["role"] for r in classes)
    chal = sum("Challenger" in r["role"] for r in classes)
    top_cote = (classes[0].get("cote") if classes else None) or 10.0
    if bases >= 2 and top_cote <= 3.8:
        return {"voyant": "🟢", "label": "Élevé (bases solides & course lisible)",
                "commentaire": "La course présente des bases claires avec une hiérarchie nette. "
                               "Idéal pour les jeux combinés et couplés sécurisés."}
    if bases >= 1 or chal >= 3:
        return {"voyant": "🟡", "label": "Moyen (bataille disputée entre favoris)",
                "commentaire": "Course équilibrée où plusieurs prétendants peuvent viser le podium. "
                               "Intégrez au moins un outsider dans vos jeux."}
    return {"voyant": "🔴", "label": "Spéculatif (course très ouverte & rapports élevés)",
            "commentaire": "Lot très homogène et indécis. Fort potentiel de grosses cotes : "
                           "privilégiez les champs réduits et les outsiders."}


def _outsider(classes: list[dict], exclure: int, p_min: float) -> Optional[dict]:
    for r in classes[1:]:
        if r["num"] != exclure and (r.get("cote") or 0) >= 7.5 and (r.get("proba") or 0) >= p_min:
            return r
    return classes[2] if len(classes) >= 3 else None


def selections(classes: list[dict], paris_proposes: list[str], quinte: bool, lambdas: Optional[list] = None,
               avec_proba: bool = True, places: Optional[int] = None, calibration: Optional[list] = None) -> list[dict]:
    """Sélections par pari (tailles de l'origine), limitées aux paris proposés, avec la chance d'obtenir un rapport."""
    n = len(classes)
    if n < 2:
        return []
    nums = [r["num"] for r in classes]
    offerts = set(paris_proposes) if paris_proposes else set(arrivees.TYPES)
    p = np.array([r["proba"] for r in classes], dtype=float)
    p = p / p.sum()
    idx = {num: i for i, num in enumerate(nums)}
    out: list[dict] = []

    def ajoute(titre: str, type_pari: str, sel: list[int], aide: str = "", extra: Optional[dict] = None):
        if type_pari not in offerts:
            return
        lib, mini, maxi = arrivees.TYPES[type_pari]
        sel = sel[:maxi]
        if len(sel) < mini:
            return
        res = arrivees.proba_ticket(p, [idx[x] for x in sel], type_pari, lambdas, places, calibration) if avec_proba else {}
        out.append({"titre": titre, "type": type_pari, "nums": sel, "aide": aide, "proba": res.get("proba"),
                    "detail": res.get("detail", []), "combinaisons": res.get("combinaisons"), **(extra or {})})

    q8 = nums[:min(8, n)]
    bases, associes = q8[:2], q8[2:min(7, len(q8))]
    champ = {"bases": bases, "associes": associes,
             "combinaisons_champ_reduit": comb(len(associes), 3) if len(associes) >= 3 else (1 if associes else 0)}
    if quinte:
        ajoute("🏆 Quinté+ (8 chevaux hiérarchisés)", "QUINTE_PLUS", q8,
               "2 bases, puis challengers et outsiders. Champ réduit : 2 bases + associés.", {"champ_reduit": champ})
    else:
        out.append({"titre": f"🎯 Sélection prioritaire ({len(q8)} partants)", "type": None, "nums": q8,
                    "aide": "Hiérarchie de la course pour vos jeux simples, couplés, trio, multi.", "proba": None,
                    "detail": [], "combinaisons": None})
    ajoute("Tiercé (5 chevaux)", "TIERCE", nums[:5])
    ajoute("Quarté+ (6 chevaux)", "QUARTE_PLUS", nums[:6])
    ajoute("Trio (4 chevaux)", "TRIO", nums[:4])
    ajoute("2 sur 4 (3 chevaux)", "DEUX_SUR_QUATRE", nums[:3])
    ajoute("🛡️ Couplé gagnant sécurité", "COUPLE_GAGNANT", nums[:2])
    out_c = _outsider(classes, nums[0], 0.05)
    if out_c and out_c["num"] != nums[1]:
        ajoute("💣 Couplé gagnant spéculatif", "COUPLE_GAGNANT", [nums[0], out_c["num"]], "Le 1er choix avec un outsider.")
    ajoute("Couplé placé sécurité", "COUPLE_PLACE", nums[:2])
    ajoute("Couplé ordre", "COUPLE_ORDRE", nums[:2])
    ajoute("🛡️ Simple gagnant (base)", "SIMPLE_GAGNANT", nums[:1])
    ajoute("Simple placé (base)", "SIMPLE_PLACE", nums[:1])
    out_s = _outsider(classes, nums[0], 0.04)
    if out_s:
        ajoute("💣 Simple placé (outsider)", "SIMPLE_PLACE", [out_s["num"]], "Cote ≥ 7,5 avec une vraie chance.")
    for k in (4, 5, 6, 7):
        if n >= k:
            ajoute(f"Multi en {k}", "MULTI", nums[:k])
    for k in (4, 5, 6):
        if n >= k:
            ajoute(f"Mini Multi en {k}", "MINI_MULTI", nums[:k])
    ajoute("Super 4 (ordre)", "SUPER_QUATRE", nums[:4])
    return out
