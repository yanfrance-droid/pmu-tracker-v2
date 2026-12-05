"""Conseils de jeu et repères sur les outsiders, tirés de l'étude de l'historique (décembre 2025 → décembre 2026,
recherche puis contrôle sur une période jamais regardée ; voir docs/BASE_DE_CONNAISSANCES.md, « Études »).

Ce ne sont PAS des promesses de gain : aucune façon de jouer n'est rentable de façon prouvée. Les conseils disent
quels paris perdent le moins ; les repères disent quels outsiders gagnent un peu plus (ou moins) souvent que leur cote
ne l'annonce. Tout est calculé avec des informations connues avant le départ.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

OUTSIDER_MIN, OUTSIDER_MAX = 10.0, 50.0
DEFERRE = {"D4", "DA", "DP", "PA-DP", "DA-PP"}


def conseil_course(voyant: Optional[str]) -> Optional[dict]:
    """Conseil selon le degré de confiance de la course (🟢 / 🟡 / 🔴)."""
    if voyant == "🟢":
        return {"voyant": voyant, "texte": "Course lisible : le simple placé et le couplé placé sur les premiers de "
                "l’appli sont les paris qui perdent le moins. Mini Multi, Quinté+ et couplé ordre perdent le plus."}
    if voyant == "🟡":
        return {"voyant": voyant, "texte": "Course disputée : jouez petit. Le simple placé et le couplé placé restent "
                "les paris les moins coûteux ; évitez Mini Multi et Quinté+."}
    if voyant == "🔴":
        return {"voyant": voyant, "texte": "Course très ouverte : même les favoris y perdent beaucoup. À jouer très "
                "petit, ou pas du tout."}
    return None


def _entraineur_30j(fb, key: Optional[str], jour: date) -> tuple[int, int]:
    dq = fb.s.entraineurs.get(key) if key else None          # .get : ne crée rien dans l'état partagé
    if not dq:
        return 0, 0
    recents = [g for j, g in dq if 0 < (jour - j).days <= 30]
    return sum(recents), len(recents)


def reperes(p: dict, cote: Optional[float], fb, jour: date) -> list[dict]:
    """Repères sur un outsider (cote 10 à 50) ou un tocard (> 50). `type` : 'signal' (plutôt favorable) ou 'piege'."""
    if not cote or cote < OUTSIDER_MIN or p.get("statut") == "NON_PARTANT":
        return []
    if cote > OUTSIDER_MAX:
        return [{"type": "piege", "court": "Tocard surjoué",
                 "texte": "Cote au-delà de 50 : ces chevaux sont les plus surjoués de tous (−43 % en moyenne sur l’historique)."}]
    out = []
    runs = list(fb.s.chevaux.get(p.get("cheval_id"), ())) if p.get("cheval_id") else []
    last = runs[-1] if runs else None
    # pièges : signaux vus par tout le monde, donc surjoués
    if p.get("avis") == "POSITIF":
        out.append({"type": "piege", "court": "Avis PMU positif : surjoué",
                    "texte": "Les outsiders à avis PMU positif gagnent moins souvent que leur cote ne l’annonce."})
    if last and last.top3:
        out.append({"type": "piege", "court": "Placé la dernière fois : surjoué",
                    "texte": "Les outsiders qui sortent d’une place sont surjoués : ils gagnent moins souvent que leur cote ne l’annonce."})
    # signaux plutôt favorables
    ref = p.get("cote_reference")
    if ref and cote <= 0.7 * ref:
        out.append({"type": "signal", "court": "Cote en forte baisse",
                    "texte": "Cote en baisse de 30 % ou plus depuis le matin : ces outsiders gagnent un peu plus souvent que les autres."})
    if last and p.get("ferrure") in DEFERRE and last.ferrure not in DEFERRE:
        out.append({"type": "signal", "court": "Déferré pour l’occasion",
                    "texte": "Déferré alors qu’il ne l’était pas à sa dernière course : signal un peu favorable."})
    w, n = _entraineur_30j(fb, p.get("entraineur_key"), jour)
    if n >= 10 and w / n >= 0.20:
        out.append({"type": "signal", "court": "Entraîneur en forme",
                    "texte": f"Entraîneur en forme ce mois-ci ({w} victoires sur {n} courses) : signal un peu favorable."})
    return out
