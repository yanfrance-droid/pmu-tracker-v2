"""Suivi de fiabilité des sélections proposées par l'appli (sans aucun jeu réel).

- **En direct** : les sélections par pari de chaque course sont figées 3 min avant le départ (table
  `selections_figees`, source 'direct'), jamais modifiées ensuite.
- **Reconstitué** : sur la période de test du modèle (courses récentes jamais vues à l'apprentissage), les mêmes
  sélections sont recalculées sans fuite : historique arrêté à la veille, modèle appris sans ces courses
  (coefficients de validation) ou cotes du marché, cotes de départ. Clairement marqué « reconstitué ».
- Chaque sélection est comparée à l'arrivée et aux rapports officiels (`rapports_detail`) : touchée ou non, niveau
  (ordre, désordre, bonus…) et rendement théorique pour 1 € par combinaison. Même calcul pour les mêmes paris joués
  sur les favoris du PMU (référence).
"""
from __future__ import annotations

import json
import logging
import time
from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import combinations, permutations
from typing import Optional

import numpy as np

from . import arrivees, db, model, strategies
from .bilan import _ic_roi
from .features import FeatureBuilder, load_history

log = logging.getLogger("suivi")

ORDONNES = {"COUPLE_ORDRE", "TRIO_ORDRE", "SUPER_QUATRE"}
TAILLE = {"SIMPLE_GAGNANT": 1, "SIMPLE_PLACE": 1, "COUPLE_GAGNANT": 2, "COUPLE_PLACE": 2, "COUPLE_ORDRE": 2,
          "DEUX_SUR_QUATRE": 2, "TRIO": 3, "TRIO_ORDRE": 3, "TIERCE": 3, "QUARTE_PLUS": 4, "QUINTE_PLUS": 5,
          "SUPER_QUATRE": 4}
MULTIS = {"MULTI", "MINI_MULTI"}
# ordre d'affichage : celui de l'écran « Sélections par pari »
ORDRE_AFFICHAGE = ["QUINTE_PLUS", "TIERCE", "QUARTE_PLUS", "TRIO", "DEUX_SUR_QUATRE", "COUPLE_GAGNANT", "COUPLE_PLACE",
                   "COUPLE_ORDRE", "SIMPLE_GAGNANT", "SIMPLE_PLACE", "MULTI", "MINI_MULTI", "SUPER_QUATRE", "TRIO_ORDRE"]
N_SIMU_RECONSTITUTION = 2000


# ------------------------------------------------------------------ évaluation d'une sélection

def _rang_ordonne(type_pari: str, libelle: Optional[str]) -> bool:
    if type_pari in ORDONNES:
        return True
    l = (libelle or "").lower()
    return "ordre" in l and "sordre" not in l


def _lignes(type_pari: str, rapports: list[dict]) -> list[dict]:
    """Rapports du pari (national, sinon international), hors lignes « NP » (non-partant)."""
    for t in (type_pari, type_pari + "_INTERNATIONAL", "E_" + type_pari):
        rows = [r for r in rapports if r["type_pari"] == t and "NP" not in r["combinaison"]]
        if rows:
            return rows
    return []


def evaluer(type_pari: str, nums: list[int], rapports: list[dict]) -> Optional[dict]:
    """Ce qu'aurait donné la sélection jouée en combiné, 1 € par combinaison.

    `nums` dans l'ordre de l'appli (sert pour les paris dans l'ordre). Renvoie None si le pari n'a pas de rapports
    pour cette course (pari non proposé, course étrangère, annulation)."""
    rows = _lignes(type_pari, rapports)
    if not rows or not nums:
        return None
    if type_pari in MULTIS:
        n = len(nums)
        rows = [r for r in rows if (r.get("libelle") or "").strip().endswith(f"en {n}")]
        if not rows:
            return None
        combos = [tuple(nums)]
    else:
        k = TAILLE.get(type_pari)
        if not k or len(nums) < k:
            return None
        if type_pari in ORDONNES:
            combos = [tuple(nums)] if len(nums) == k else list(permutations(nums, k))
        else:
            combos = list(combinations(nums, k))
    lignes = []
    for r in rows:
        try:
            t = tuple(int(x) for x in r["combinaison"].split("-"))
        except ValueError:
            continue
        lignes.append((t, set(t), r["dividende_1e"] or 0.0, r.get("libelle"), _rang_ordonne(type_pari, r.get("libelle"))))
    gain, meilleur, niveau = 0.0, 0.0, None
    for C in combos:
        sC = set(C)
        best, lib = 0.0, None
        for t, s, div, libelle, ordonne in lignes:
            if not s <= sC:
                continue
            if ordonne and tuple(x for x in C if x in s) != t:
                continue
            if div > best:
                best, lib = div, libelle
        gain += best
        if best > meilleur:
            meilleur, niveau = best, lib
    return {"mise": float(len(combos)), "gain": round(gain, 2), "touche": gain > 0, "niveau": niveau}


# ------------------------------------------------------------------ figer en direct

def figer(v: dict, source: str = "direct") -> bool:
    """Fige les sélections d'une vue course (service.course_view) — appelé 3 min avant le départ."""
    c = v["course"]
    classes = [r for r in v["partants"] if not r["non_partant"] and r.get("proba")]
    if len(classes) < 3:
        return False
    mod = model.load()
    from .service import lambdas_pour
    sels = strategies.selections(classes, c["paris_proposes"], c["quinte"], lambdas_pour(mod, c["groupe"]),
                                 avec_proba=False)
    favoris = [r["num"] for r in sorted((r for r in classes if r.get("cote")), key=lambda r: (r["cote"], r["num"]))]
    with db.session() as con:
        cur = con.execute("INSERT OR IGNORE INTO selections_figees VALUES (?,?,?,?,?,?,?,?,?)",
                          (c["course_id"], int(time.time() * 1000), source, v["modele"].get("version") or "marche",
                           c["groupe"], (c.get("difficulte") or {}).get("voyant"), int(bool(c["quinte"])),
                           json.dumps([{"titre": s["titre"], "type": s["type"], "nums": s["nums"]} for s in sels if s["type"]],
                                      ensure_ascii=False),
                           json.dumps(favoris)))
        return cur.rowcount > 0


# ------------------------------------------------------------------ reconstitution du passé (sans fuite)

def _probas_validation(mod: Optional[dict], groupe: str, feats: dict, nums: list[int], cotes: dict) -> tuple[np.ndarray, str]:
    """Probabilités telles que l'appli les aurait affichées : modèle de validation (appris sans ces courses) s'il
    est adopté, sinon le marché."""
    inv = np.array([1 / cotes[n] for n in nums])
    p_m = inv / inv.sum()
    g = ((mod or {}).get("groupes") or {}).get(groupe) or {}
    val = g.get("validation")
    if g.get("statut") == "adopte" and val:
        X = np.array([[feats[n][f] for f in val.get("features") or mod["features"]] for n in nums], dtype=float)
        return model._softmax(((X - np.array(val["mu"])) / np.array(val["sd"])) @ np.array(val["coef"])), "modele"
    return p_m, "marche"


def debut_reconstitution(mod: Optional[dict]) -> date:
    """Début de la période de test (courses jamais vues), commune à toutes les disciplines ; 90 jours sinon."""
    debuts = [g["validation"]["debut_test"] for g in ((mod or {}).get("groupes") or {}).values()
              if isinstance(g, dict) and g.get("validation")]
    return date.fromisoformat(min(debuts)) if debuts else date.today() - timedelta(days=90)


def reconstituer(verbose: bool = False) -> int:
    """Recalcule les sélections des courses passées de la période de test. Remplace l'ancienne reconstitution,
    ne touche jamais aux sélections figées en direct."""
    mod = model.load()
    debut = debut_reconstitution(mod)
    lam = {g: (((mod or {}).get("arrivees") or {}).get(g) or {}).get("lambdas") for g in model.GROUPES}
    version = f"reconstitue-{(mod or {}).get('version') or 'marche'}"
    n = 0
    with db.session() as con:
        deja = {r[0] for r in con.execute("SELECT course_id FROM selections_figees WHERE source='direct'")}
        lignes = []
        fb = FeatureBuilder()
        for c, ps in load_history(con):
            if c["jour"] >= debut.isoformat() and c["arrivee_definitive"] and c["groupe"] in model.GROUPES \
                    and c["course_id"] not in deja:
                ligne = _reconstituer_course(fb, c, ps, mod, lam.get(c["groupe"]), version)
                if ligne:
                    lignes.append(ligne)
            fb.add_result(c, ps)
        con.execute("DELETE FROM selections_figees WHERE source='reconstitue'")
        con.executemany("INSERT OR IGNORE INTO selections_figees VALUES (?,?,?,?,?,?,?,?,?)", lignes)
        n = len(lignes)
        con.execute("INSERT OR REPLACE INTO meta VALUES ('suivi_reconstitution', ?)",
                    (json.dumps({"debut": debut.isoformat(), "courses": n, "le": time.strftime("%Y-%m-%d %H:%M"),
                                 "modele": (mod or {}).get("version")}),))
    _CACHE.clear()
    if verbose:
        print(f"Suivi reconstitué : {n} courses depuis le {debut}")
    return n


def _reconstituer_course(fb, c, ps, mod, lambdas, version) -> Optional[tuple]:
    actifs = [p for p in ps if p.get("statut") != "NON_PARTANT"]
    cotes = {p["num"]: p["cote_finale"] for p in actifs if p.get("cote_finale") and p["cote_finale"] > 1.0}
    if len(actifs) < 3 or len(cotes) != len(actifs):
        return None
    nums = [p["num"] for p in actifs]
    feats = fb.features(c, ps, cotes)
    p, _ = _probas_validation(mod, c["groupe"], feats, nums, cotes)
    pp = arrivees.probas_place(p, lambdas, arrivees.simuler(p, lambdas, n=N_SIMU_RECONSTITUTION,
                                                             profondeur=arrivees.nb_places_payees(len(p))))
    runners = []
    for i, x in enumerate(actifs):
        ref = x.get("cote_reference")
        runners.append({"num": x["num"], "proba": float(p[i]), "cote": cotes[x["num"]], "avis": x.get("avis"),
                        "ferrure": x.get("ferrure"), "p_place": float(pp[i]),
                        "evolution_pct": round(100 * (cotes[x["num"]] / ref - 1), 1) if ref else None})
    runners.sort(key=lambda r: -r["proba"])
    for r in runners:
        r["role"] = strategies.role(r)
    voyant = strategies.difficulte(runners)["voyant"]
    sels = strategies.selections(runners, arrivees.paris_proposes(json.loads(c["paris"] or "[]")), bool(c["quinte"]),
                                 lambdas, avec_proba=False)
    favoris = [r["num"] for r in sorted(runners, key=lambda r: (r["cote"], r["num"]))]
    return (c["course_id"], int(time.time() * 1000), "reconstitue", version, c["groupe"], voyant, int(bool(c["quinte"])),
            json.dumps([{"titre": s["titre"], "type": s["type"], "nums": s["nums"]} for s in sels if s["type"]],
                       ensure_ascii=False),
            json.dumps(favoris))


# ------------------------------------------------------------------ statistiques

_CACHE: dict = {}
CACHE_TTL = 600


def _vide():
    return {"courses": 0, "touches": 0, "mise": 0.0, "gain": 0.0}


def statistiques(source: str = "direct", jours: Optional[int] = None, groupe: Optional[str] = None) -> dict:
    with db.session() as con:
        sig = tuple(con.execute("SELECT count(*), max(fige_a) FROM selections_figees WHERE source=?", (source,)).fetchone()) \
            + tuple(con.execute("SELECT count(*) FROM courses WHERE arrivee_definitive=1").fetchone())
        cle = (source, jours, groupe)
        hit = _CACHE.get(cle)
        if hit and hit[0] == sig and time.time() - hit[1] < CACHE_TTL:
            return hit[2]
        q = """SELECT s.*, c.jour, c.arrivee, c.arrivee_definitive FROM selections_figees s JOIN courses c USING(course_id)
               WHERE s.source=?"""
        args: list = [source]
        if jours:
            q += " AND c.jour >= ?"
            args.append((date.today() - timedelta(days=jours)).isoformat())
        if groupe:
            q += " AND s.groupe = ?"
            args.append(groupe)
        q += " ORDER BY c.jour, c.depart_ts"
        rows = [dict(r) for r in con.execute(q, args)]
        raps = defaultdict(list)
        for r in con.execute("""SELECT d.* FROM rapports_detail d JOIN selections_figees s USING(course_id)
                                WHERE s.source=?""", (source,)):
            raps[r["course_id"]].append(dict(r))
        meta = con.execute("SELECT valeur FROM meta WHERE cle='suivi_reconstitution'").fetchone()
    res = _calculer(rows, raps)
    res.update({"source": source, "jours": jours, "groupe": groupe,
                "reconstitution": json.loads(meta[0]) if meta else None})
    _CACHE[cle] = (sig, time.time(), res)
    return res


def _calculer(rows: list[dict], raps: dict) -> dict:
    ordre: dict[str, int] = {}
    agg: dict[str, dict] = {}
    en_attente = evaluees = 0
    jours_vus = set()
    for r in rows:
        if not r["arrivee_definitive"]:
            en_attente += 1
            continue
        rp = raps.get(r["course_id"])
        if not rp:
            continue
        evaluees += 1
        jours_vus.add(r["jour"])
        favoris = json.loads(r["favoris"])
        for i, s in enumerate(json.loads(r["selections"])):
            ev = evaluer(s["type"], s["nums"], rp)
            if ev is None:
                continue
            fav = evaluer(s["type"], favoris[:len(s["nums"])], rp)
            t = s["titre"]
            ordre[t] = min(ordre.get(t, 99), i)
            a = agg.setdefault(t, {"type": s["type"], "nb_chevaux": len(s["nums"]), **_vide(), "rendements": [],
                                   "favoris": _vide(), "par_voyant": {}, "niveaux": Counter(), "par_jour": defaultdict(float)})
            a["nb_chevaux"] = max(a["nb_chevaux"], len(s["nums"]))
            for cible, e in ((a, ev), (a["favoris"], fav)):
                if e:
                    cible["courses"] += 1
                    cible["touches"] += int(e["touche"])
                    cible["mise"] += e["mise"]
                    cible["gain"] += e["gain"]
            a["rendements"].append(ev["gain"] / ev["mise"] - 1)
            if ev["niveau"]:
                a["niveaux"][ev["niveau"]] += 1
            v = a["par_voyant"].setdefault(r["voyant"] or "?", _vide())
            v["courses"] += 1
            v["touches"] += int(ev["touche"])
            v["mise"] += ev["mise"]
            v["gain"] += ev["gain"]
            a["par_jour"][r["jour"]] += ev["gain"] - ev["mise"]
    sorties = []
    rang_type = {t: i for i, t in enumerate(ORDRE_AFFICHAGE)}
    for t in sorted(agg, key=lambda t: (rang_type.get(agg[t]["type"], 99), ordre[t], t)):
        a = agg[t]
        cumul, courbe = 0.0, []
        for j in sorted(a["par_jour"]):
            cumul += a["par_jour"][j]
            courbe.append([j, round(cumul, 2)])
        if len(courbe) > 200:                                  # au plus 200 points pour le téléphone
            pas = len(courbe) / 200
            courbe = [courbe[int(i * pas)] for i in range(200)] + [courbe[-1]]
        sorties.append({
            "titre": t, "type": a["type"], "nb_chevaux": a["nb_chevaux"],
            **_resume(a), "ic95_rendement": _ic_roi(a["rendements"]),
            "favoris": _resume(a["favoris"]),
            "par_voyant": {k: _resume(v) for k, v in sorted(a["par_voyant"].items())},
            "niveaux": dict(a["niveaux"].most_common()),
            "courbe": courbe,
        })
    return {"selections": sorties, "courses_evaluees": evaluees, "en_attente": en_attente,
            "du": min(jours_vus) if jours_vus else None, "au": max(jours_vus) if jours_vus else None,
            "avertissement": ("Moins de 300 courses : les écarts observés peuvent être dus au hasard."
                              if evaluees < 300 else None)}


def _resume(a: dict) -> dict:
    n, m = a["courses"], a["mise"]
    return {"courses": n, "touches": a["touches"], "taux": a["touches"] / n if n else None,
            "mise": round(m, 2), "gain": round(a["gain"], 2), "resultat": round(a["gain"] - m, 2),
            "rendement": a["gain"] / m - 1 if m else None}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    reconstituer(verbose=True)
