"""Bilan honnête : prédictions figées AVANT le départ, confrontées aux arrivées et aux rapports officiels.

Trois façons de jouer 1 € en simple sont comparées sur les mêmes courses :
- « Modèle »  : le cheval de plus forte probabilité affichée ;
- « Favori »  : la cote la plus basse au même instant (référence) ;
- « Value »   : un cheval seulement quand probabilité × cote ≥ 1,15 (sinon on ne joue pas).
Plus une piste à l'essai, suivie sans être intégrée aux sélections :
- « Historique » : le n°1 de la note 📚 Historique, seulement s'il n'est pas dans les 3 favoris (4e cote ou au-delà).
  Étude du 06/12/2026 (5 876 courses jamais vues) : +26 % en simple gagnant, fourchette −5 % à +66 %, non prouvé.
  Notée à partir des pronostics figés qui contiennent la note historique (depuis la v2.0.40).
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from typing import Optional

from . import db


def _ic_roi(gains: list[float]) -> Optional[list[float]]:
    n = len(gains)
    if n < 2:
        return None
    m = sum(gains) / n
    sd = math.sqrt(sum((g - m) ** 2 for g in gains) / (n - 1))
    return [m - 1.96 * sd / math.sqrt(n), m + 1.96 * sd / math.sqrt(n)]


RANGS = 4


def _compter_rangs(acc: dict, r: dict, arr: list) -> None:
    """Classement figé avant le départ : appli (chance affichée = modèle, sinon cotes) et favoris (cote croissante).
    Pour chaque rang 1 à 4 : a-t-il gagné ? fini dans les 3 premiers ?"""
    try:
        pr = {int(k): v for k, v in json.loads(r["probas"] or "{}").items()}
    except (ValueError, TypeError):
        return
    if len(pr) < 3 or not arr:
        return
    appli = sorted(pr, key=lambda n: (-((pr[n].get("p_modele") if pr[n].get("p_modele") is not None
                                          else pr[n].get("p_marche")) or 0), n))
    favoris = sorted(pr, key=lambda n: (pr[n].get("cote") or 1e9, n))
    for g in (r.get("groupe") or "AUTRE", "TOUTES"):
        for source, ordre in (("appli", appli), ("favori", favoris)):
            for k, num in enumerate(ordre[:RANGS]):
                c = acc.setdefault((g, source, k + 1), [0, 0, 0])
                c[0] += int(arr[0] == num)
                c[1] += int(num in arr[:3])
                c[2] += 1


def choix_historique(probas: dict) -> tuple[bool, Optional[int]]:
    """(note historique disponible ?, n° du 1er de l'Historique s'il est hors des 3 favoris, sinon None)."""
    pr = {int(k): v for k, v in probas.items()}
    if len(pr) < 3 or any(v.get("p_historique") is None for v in pr.values()):
        return False, None
    n1 = max(pr, key=lambda n: (pr[n]["p_historique"], -n))
    favoris = sorted(pr, key=lambda n: (pr[n].get("cote") or 1e9, n))
    return True, (n1 if favoris.index(n1) >= 3 else None)


def _rangs(acc: dict) -> dict:
    """{groupe: {source: [{rang, courses, gagnant, place}]}}"""
    out: dict = {}
    for (g, source, k), (gg, pl, n) in sorted(acc.items()):
        out.setdefault(g, {}).setdefault(source, []).append(
            {"rang": k, "courses": n, "gagnant": gg / n if n else None, "place": pl / n if n else None})
    return out


def bilan(jours: Optional[int] = None) -> dict:
    q = """SELECT p.*, c.arrivee, c.arrivee_definitive, c.jour, c.libelle, c.hippodrome, c.reunion, c.course, c.groupe
           FROM predictions p JOIN courses c USING(course_id)"""
    args: list = []
    if jours:
        q += " WHERE c.jour >= ?"
        args.append((date.today() - timedelta(days=jours)).isoformat())
    q += " ORDER BY c.jour DESC, c.depart_ts DESC"
    with db.session() as con:
        rows = [dict(r) for r in con.execute(q, args)]
        div: dict = {}
        for r in con.execute("SELECT course_id, type_pari, combinaison, dividende_1e FROM rapports "
                             "WHERE type_pari IN ('SIMPLE_GAGNANT','SIMPLE_PLACE')"):
            div.setdefault(r[0], {}).setdefault(r[1], {})[r[2]] = r[3]
    strategies = {k: {"mises": 0, "gagnants": 0, "places": 0, "gains_sg": [], "gains_sp": []}
                  for k in ("modele", "favori", "value", "historique")}
    detail = []
    en_attente = 0
    suivies_historique = 0                    # courses figées avec la note historique (le filtre n'en retient qu'une partie)
    par_rang: dict = {}                       # (groupe, source, rang) -> [gagnés, placés, courses]
    for r in rows:
        if not r["arrivee_definitive"]:
            en_attente += 1
            continue
        arr = json.loads(r["arrivee"] or "[]")
        d = div.get(r["course_id"], {})
        sg, sp = d.get("SIMPLE_GAGNANT", {}), d.get("SIMPLE_PLACE", {})
        ligne = {"course_id": r["course_id"], "jour": r["jour"], "course": f"R{r['reunion']}C{r['course']}",
                 "libelle": r["libelle"], "hippodrome": r["hippodrome"], "arrivee": arr[:5]}
        try:
            avec_h, choix_h = choix_historique(json.loads(r["probas"] or "{}"))
        except (ValueError, TypeError, AttributeError):
            avec_h, choix_h = False, None
        suivies_historique += int(avec_h and bool(sg))
        for k, num in (("modele", r["choix_modele"]), ("favori", r["choix_favori"]), ("value", r["choix_value"]),
                       ("historique", choix_h)):
            ligne[k] = num
            if num is None or not sg:
                continue
            s = strategies[k]
            s["mises"] += 1
            s["gagnants"] += int(arr[:1] == [num])
            s["places"] += int(str(num) in sp)
            s["gains_sg"].append(sg.get(str(num), 0.0) - 1)
            if sp:
                s["gains_sp"].append(sp.get(str(num), 0.0) - 1)
        detail.append(ligne)
        _compter_rangs(par_rang, r, arr)
    res = {}
    for k, s in strategies.items():
        n = s["mises"]
        res[k] = {
            "mises": n,
            "taux_gagnant": s["gagnants"] / n if n else None,
            "taux_place": s["places"] / n if n else None,
            "roi_simple_gagnant": sum(s["gains_sg"]) / n if n else None,
            "roi_simple_place": sum(s["gains_sp"]) / len(s["gains_sp"]) if s["gains_sp"] else None,
            "resultat_euros_sg": round(sum(s["gains_sg"]), 2),
            "ic95_roi_sg": _ic_roi(s["gains_sg"]),
            "ic95_roi_sp": _ic_roi(s["gains_sp"]),
        }
    res["historique"]["courses_suivies"] = suivies_historique
    return {"strategies": res, "courses_evaluees": len(detail), "rangs": _rangs(par_rang), "en_attente": en_attente, "detail": detail[:200],
            "avertissement": ("Moins de 300 courses : les écarts observés peuvent être dus au hasard."
                              if len(detail) < 300 else None)}
