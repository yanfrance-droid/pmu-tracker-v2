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


# Simple placé sur le favori des parieurs, sur l'historique (déc. 2025 → déc. 2026, cotes du départ, vrais rapports) :
# (discipline, places payées) → (% de fois dans les places, rendement moyen en %). C'est le pari qui perd le moins.
# Places payées d'après les chevaux déclarés, non-partants compris (outils/etude_place_favori.py, refait le 27/12/2026).
PLACE_FAVORI = {("TROT", 3): (61, -2), ("TROT", 2): (68, -3), ("PLAT", 3): (60, -9), ("PLAT", 2): (64, -10),
                ("OBSTACLE", 3): (61, -6), ("OBSTACLE", 2): (66, -1)}


def pari_moins_perdant(runners: list[dict], groupe: Optional[str], places: int, proposes: list[str]) -> Optional[dict]:
    """Le pari qui perd le moins sur l'historique : le simple placé sur le favori des parieurs (plus petite cote)."""
    ref = PLACE_FAVORI.get((groupe, places))
    if not ref or "SIMPLE_PLACE" not in (proposes or []):
        return None
    fav = next((r for r in runners if r.get("rang_marche") == 1 and not r.get("non_partant")), None)
    if not fav:
        return None
    pct, rdt = ref
    perte = "à peu près à l’équilibre" if rdt == 0 else f"une perte moyenne de {-rdt} %"
    texte = (f"Pari qui perd le moins : simple placé sur le n°{fav['num']} {fav.get('nom') or ''} (favori des parieurs). "
             f"Sur l’historique, le favori finit dans les {places} premiers {pct} fois sur 100, pour {perte} des mises.")
    if fav.get("p_place"):
        texte += f" Ici, l’appli lui donne {round(100 * fav['p_place'])} % de chances d’être placé."
    return {"num": fav["num"], "places": places, "pct_historique": pct, "rendement": rdt,
            "p_place": fav.get("p_place"), "texte": texte}


def plus_rapides(partants: list[dict], fb, jour: date, groupe: Optional[str]) -> set:
    """Trot : les 3 partants aux meilleures réductions kilométriques récentes (meilleure des 5 dernières courses de
    l'année écoulée). À cote égale, les outsiders concernés se placent environ 15 % plus souvent (étude « vitesse »)."""
    if groupe != "TROT":
        return set()
    best = {}
    for p in partants:
        if p.get("statut") == "NON_PARTANT" or not p.get("cheval_id"):
            continue
        dq = fb.s.chevaux.get(p["cheval_id"])            # .get : ne crée rien dans l'état partagé
        runs = [r for r in (dq or ()) if 0 < (jour - r.jour).days <= 365][-5:]
        temps = [r.red for r in runs if r.red]
        if temps:
            best[p["num"]] = min(temps)
    if len(best) < 4:                                    # trop peu de chronos pour comparer le lot
        return set()
    return set(sorted(best, key=lambda n: (best[n], n))[:3])


def _entraineur_30j(fb, key: Optional[str], jour: date) -> tuple[int, int]:
    dq = fb.s.entraineurs.get(key) if key else None          # .get : ne crée rien dans l'état partagé
    if not dq:
        return 0, 0
    recents = [g for j, g in dq if 0 < (jour - j).days <= 30]
    return sum(recents), len(recents)


def repere_corde(corde_auto: Optional[int]) -> list[dict]:
    """Place derrière l'autostart (trot), pour tous les chevaux (étude « corde », recherche puis contrôle)."""
    if corde_auto is None:
        return []
    if 4 <= corde_auto <= 6:
        return [{"type": "signal", "court": "Bien placé à l’autostart", "carte": True,
                 "texte": f"N°{corde_auto} derrière l’autostart : les n°4 à 6 gagnent 10 à 15 % plus souvent que leur cote "
                          "ne l’annonce. C’est la place la plus sous-estimée par les parieurs."}]
    if corde_auto in (2, 3):
        return [{"type": "piege", "court": "Corde 2-3 surjouée", "carte": True,
                 "texte": f"N°{corde_auto} derrière l’autostart : les n°2 et 3 gagnent moins souvent que leur cote ne "
                          "l’annonce (souvent enfermés à la corde)."}]
    if corde_auto >= 10:
        return [{"type": "piege", "court": "2ᵉ ligne à l’autostart", "carte": True,
                 "texte": f"N°{corde_auto} : départ en 2ᵉ ligne. Ces chevaux se placent 15 à 19 fois sur 100, contre "
                          "environ 30 en 1ʳᵉ ligne, et ceux des n°12 à 14 sont en plus surjoués."}]
    return []


def repere_ferrure(regarni: bool, jour_j: bool) -> list[dict]:
    """Trot, tous les chevaux (étude « déferrage », recherche puis contrôle)."""
    if regarni:
        return [{"type": "piege", "court": "Regarni", "carte": True,
                 "texte": "Ferré alors qu’il courait déferré à sa dernière course : ces chevaux se placent environ "
                          "1 fois sur 10 et gagnent 20 % moins souvent que leur cote ne l’annonce (très surjoués)."}]
    if jour_j:
        return [{"type": "signal", "court": "Déferré pour le jour J",
                 "texte": "Déferré alors qu’il ne l’était pas, chez un entraîneur qui déferre rarement : ces chevaux "
                          "gagnent 30 à 50 % plus souvent que leur cote ne l’annonce (effet fort, sur peu de cas)."}]
    return []


def reperes(p: dict, cote: Optional[float], fb, jour: date, rapide: bool = False,
            corde_auto: Optional[int] = None, regarni: bool = False, jour_j: bool = False) -> list[dict]:
    """Repères : place à l'autostart (tous les chevaux), puis outsider (cote 10 à 50) ou tocard (> 50).
    `type` : 'signal' (plutôt favorable) ou 'piege'."""
    if not cote or p.get("statut") == "NON_PARTANT":
        return []
    out = repere_corde(corde_auto) + repere_ferrure(regarni, jour_j)
    if cote < OUTSIDER_MIN:
        return out
    if cote > OUTSIDER_MAX:
        return out + [{"type": "piege", "court": "Tocard surjoué",
                       "texte": "Cote au-delà de 50 : ces chevaux sont les plus surjoués de tous (−43 % en moyenne sur l’historique)."}]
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
                    "texte": "Cote en baisse de 30 % ou plus par rapport à la cote de référence du PMU (relevée environ 30 min avant "
                             "le départ) : ces outsiders gagnent un peu plus souvent que les autres."})
    if last and p.get("ferrure") in DEFERRE and last.ferrure not in DEFERRE and not jour_j:   # pas deux fois
        out.append({"type": "signal", "court": "Déferré pour l’occasion",
                    "texte": "Déferré alors qu’il ne l’était pas à sa dernière course : signal un peu favorable."})
    if rapide:
        out.append({"type": "signal", "court": "Parmi les plus rapides du lot",
                    "texte": "Une des 3 meilleures réductions kilométriques récentes de la course : à cote égale, ces "
                             "outsiders finissent dans les 3 premiers environ 15 % plus souvent que les autres."})
    w, n = _entraineur_30j(fb, p.get("entraineur_key"), jour)
    if n >= 10 and w / n >= 0.20:
        out.append({"type": "signal", "court": "Entraîneur en forme",
                    "texte": f"Entraîneur en forme ce mois-ci ({w} victoires sur {n} courses) : signal un peu favorable."})
    return out
