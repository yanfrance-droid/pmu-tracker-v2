"""Probabilités d'arrivée (placé, couplé, trio, tiercé, quarté, quinté…) à partir des chances de victoire.

Méthode « Harville escompté » (Lo & Bacon-Shone ; utilisée par les parieurs professionnels) : la 2e place est
tirée parmi les chevaux restants avec des poids p^λ2, la 3e avec p^λ3, etc. Les λ < 1 corrigent le biais connu
de Harville (il surestime les favoris pour les places). Les λ sont calibrés sur NOS arrivées réelles, par discipline.
"""
from __future__ import annotations

import json
from itertools import combinations
from math import comb
from typing import Optional

import numpy as np

LAMBDAS_DEFAUT = [1.0, 0.81, 0.65, 0.6, 0.6]      # valeurs de la littérature, remplacées après calibration
N_SIMU = 20000


# ------------------------------------------------------------------ calibration

def _ll_position(p: np.ndarray, deja: list[int], choisi: int, lam: float) -> float:
    w = p ** lam
    w[deja] = 0.0
    return float(np.log(w[choisi] / w.sum()))


def calibrer(con, min_courses: int = 200) -> dict:
    """λ2, λ3, λ4 par groupe (maximum de vraisemblance sur les arrivées officielles, probabilités du marché)."""
    rows = con.execute("""SELECT c.course_id, c.groupe, c.arrivee FROM courses c
                          WHERE c.arrivee_definitive=1 AND c.groupe IS NOT NULL""").fetchall()
    cotes: dict = {}
    for r in con.execute("SELECT course_id, num, cote_finale, statut FROM partants WHERE cote_finale > 1"):
        if r["statut"] != "NON_PARTANT":
            cotes.setdefault(r["course_id"], {})[r["num"]] = r["cote_finale"]
    par_groupe: dict = {}
    for r in rows:
        arr = json.loads(r["arrivee"] or "[]")
        cs = cotes.get(r["course_id"], {})
        if len(cs) < 6 or len(arr) < 4 or not all(a in cs for a in arr[:4]):
            continue
        nums = list(cs)
        inv = np.array([1 / cs[n] for n in nums])
        par_groupe.setdefault(r["groupe"], []).append((inv / inv.sum(), [nums.index(a) for a in arr[:4]]))
    grille = np.round(np.arange(0.20, 1.21, 0.01), 2)
    out = {}
    for g, courses in par_groupe.items():
        if len(courses) < min_courses:
            continue
        lam = [1.0]
        for pos in (1, 2, 3):                      # 2e, 3e, 4e place
            ll = [sum(_ll_position(p, idx[:pos], idx[pos], l) for p, idx in courses) for l in grille]
            lam.append(float(grille[int(np.argmax(ll))]))
        lam.append(lam[-1])                        # 5e place : comme la 4e
        out[g] = {"lambdas": lam, "courses": len(courses)}
    return out


# ------------------------------------------------------------------ simulation

def simuler(p: np.ndarray, lambdas: Optional[list] = None, n: int = N_SIMU, profondeur: int = 5,
            graine: int = 12345) -> np.ndarray:
    """Tire n arrivées (indices des chevaux, profondeur premières places). Astuce de Gumbel, vectorisée."""
    lam = list(lambdas or LAMBDAS_DEFAUT)
    k = min(profondeur, len(p))
    rng = np.random.default_rng(graine)
    logp = np.log(np.clip(p, 1e-9, None))
    pris = np.zeros((n, len(p)), dtype=bool)
    ordres = np.empty((n, k), dtype=np.int16)
    for pos in range(k):
        l = lam[min(pos, len(lam) - 1)]
        z = l * logp + rng.gumbel(size=(n, len(p)))
        z[pris] = -np.inf
        choix = z.argmax(axis=1)
        ordres[:, pos] = choix
        pris[np.arange(n), choix] = True
    return ordres


def nb_places_payees(nb_declares: int) -> int:
    """Simple placé PMU : 3 places à partir de 8 chevaux DÉCLARÉS, 2 places de 4 à 7. Les non-partants comptent :
    8 déclarés et 1 non-partant = 3 places payées (vérifié sur les rapports officiels, voir base de connaissances)."""
    return 3 if nb_declares >= 8 else 2 if nb_declares >= 4 else 1


def places_exactes(p: np.ndarray, lambdas: Optional[list], m: int) -> np.ndarray:
    """Chance de chaque cheval de finir dans les m premiers (1 à 3) : même modèle que `simuler`, par formule exacte."""
    n = len(p)
    if n <= m:
        return np.ones(n)
    lam = list(lambdas or LAMBDAS_DEFAUT)
    q = np.clip(np.asarray(p, dtype=float), 1e-9, None)
    p1 = q ** lam[0]
    p1 = p1 / p1.sum()
    out = p1.copy()
    if m >= 2:
        w2 = q ** lam[1]
        deux = p1[:, None] * w2[None, :] / (w2.sum() - w2)[:, None]           # [i, j] : i 1er puis j 2e
        np.fill_diagonal(deux, 0.0)
        out += deux.sum(axis=0)
    if m >= 3:
        w3 = q ** lam[2]
        reste = w3.sum() - w3[:, None] - w3[None, :]
        np.fill_diagonal(reste, 1.0)
        t = deux / np.maximum(reste, 1e-300)
        out += w3 * (t.sum() - t.sum(axis=0) - t.sum(axis=1))                 # 3e, ni 1er ni 2e
    return np.clip(out, 0.0, 1.0)


def probas_place(p: np.ndarray, lambdas: Optional[list] = None, places: Optional[int] = None,
                 calibration: Optional[list] = None) -> np.ndarray:
    """Chances d'être placé. `places` : nombre de places payées (d'après les chevaux déclarés, non-partants compris) ;
    `calibration` : correction apprise sur les arrivées réelles (`calibrer_places`), None = aucune."""
    m = places if places is not None else nb_places_payees(len(p))
    x = places_exactes(p, lambdas, m)
    return x if len(p) <= m else appliquer_calibration(x, calibration)


# ------------------------------------------------------------------ calibration des chances de placé

def _logit(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 1e-6, 1 - 1e-6)
    return np.log(x / (1 - x))


def appliquer_calibration(x: np.ndarray, coef: Optional[list]) -> np.ndarray:
    """logit(corrigé) = a + b·logit(x) + c·logit(x)². Toujours croissante : l'ordre des chevaux ne change jamais."""
    if not coef:
        return x
    a, b, c = coef
    z = _logit(x)
    if abs(c) > 1e-12:                                 # au-delà du sommet de la parabole : palier
        sommet = -b / (2 * c)
        z = np.minimum(z, sommet) if c < 0 else np.maximum(z, sommet)
    return 1 / (1 + np.exp(-(a + b * z + c * z * z)))


def _regression(x: np.ndarray, y: np.ndarray) -> list:
    z = _logit(x)
    X = np.stack([np.ones_like(z), z, z * z], axis=1)
    t = np.array([0.0, 1.0, 0.0])
    for _ in range(30):
        q = 1 / (1 + np.exp(-np.clip(X @ t, -30, 30)))
        pas = np.linalg.solve((X.T * (q * (1 - q))) @ X + 1e-6 * np.eye(3), X.T @ (y - q))
        t = t + pas
        if np.abs(pas).max() < 1e-8:
            break
    return [float(v) for v in t]


def _ll_places(courses: list, coef: Optional[list]) -> np.ndarray:
    out = []
    for x, y in courses:
        q = np.clip(appliquer_calibration(x, coef), 1e-6, 1 - 1e-6)
        out.append(np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)))
    return np.array(out)


def _tranches(courses: list, coef: Optional[list]) -> list[dict]:
    x = np.concatenate([appliquer_calibration(a, coef) for a, _ in courses])
    y = np.concatenate([b for _, b in courses])
    out = []
    for lo, hi in ((0, .2), (.2, .35), (.35, .5), (.5, .65), (.65, .8), (.8, 1.01)):
        m = (x >= lo) & (x < hi)
        if m.any():
            out.append({"tranche": f"{round(lo * 100)}-{min(100, round(hi * 100))} %", "n": int(m.sum()),
                        "annonce": float(x[m].mean()), "reel": float(y[m].mean())})
    return out


def calibrer_places(train: list, test: list, complet: list, ic95) -> dict:
    """Correction des chances de placé, apprise sur `train` et jugée sur `test` (courses jamais vues) : retenue seulement
    si le gain de log-vraisemblance est sûr (IC 95 % > 0), puis réapprise sur `complet`.
    Chaque course = (chances de placé non corrigées, 1 si le cheval a été placé, sinon 0)."""
    if len(train) < 200 or len(test) < 100:
        return {"retenue": False, "courses": len(test), "coef": None, "coef_validation": None}
    coef = _regression(np.concatenate([x for x, _ in train]), np.concatenate([y for _, y in train]))
    diff = _ll_places(test, coef) - _ll_places(test, None)
    lo, hi = ic95(diff)
    retenue = bool(lo > 0)
    final = _regression(np.concatenate([x for x, _ in complet]), np.concatenate([y for _, y in complet]))
    return {"retenue": retenue, "courses": len(test), "apport": float(diff.mean()), "ic95": [lo, hi],
            "coef": final if retenue else None, "coef_validation": coef if retenue else None,
            "avant": _tranches(test, None), "apres": _tranches(test, coef)}


# ------------------------------------------------------------------ tickets

# Codes = ceux de l'API PMU (sans préfixe E_ ni suffixe _INTERNATIONAL).
# (libellé, nb mini, nb maxi de chevaux) — règles PMU :
TYPES = {
    "SIMPLE_GAGNANT": ("Simple gagnant", 1, 1),     # le 1er
    "SIMPLE_PLACE": ("Simple placé", 1, 1),         # dans les 3 premiers (2 premiers si 4 à 7 déclarés)
    "COUPLE_GAGNANT": ("Couplé gagnant", 2, 8),     # les 2 premiers, dans n'importe quel ordre
    "COUPLE_PLACE": ("Couplé placé", 2, 8),         # 2 chevaux parmi les 3 premiers
    "COUPLE_ORDRE": ("Couplé ordre", 2, 8),         # les 2 premiers dans l'ordre
    "DEUX_SUR_QUATRE": ("2 sur 4", 2, 8),           # 2 chevaux parmi les 4 premiers
    "TRIO": ("Trio", 3, 8),                         # les 3 premiers, n'importe quel ordre
    "TRIO_ORDRE": ("Trio ordre", 3, 8),             # les 3 premiers dans l'ordre
    "TIERCE": ("Tiercé", 3, 8),                     # 3 premiers : ordre ou désordre
    "QUARTE_PLUS": ("Quarté+", 4, 8),               # 4 premiers : ordre, désordre, ou bonus (3 premiers)
    "QUINTE_PLUS": ("Quinté+", 5, 8),               # 5 premiers : ordre, désordre, bonus 4sur5, bonus 3
    "MULTI": ("Multi", 4, 7),                       # les 4 premiers parmi 4 à 7 chevaux joués
    "MINI_MULTI": ("Mini Multi", 4, 6),             # les 4 premiers parmi 4 à 6 chevaux joués
    "SUPER_QUATRE": ("Super 4", 4, 8),              # les 4 premiers dans l'ordre
}


def normalise_type(code: str) -> str:
    c = code[2:] if code.startswith("E_") else code
    return c.replace("_INTERNATIONAL", "")


def paris_proposes(paris: list[str]) -> list[str]:
    """Types de paris réellement proposés sur la course, dans l'ordre de TYPES."""
    offerts = {normalise_type(x) for x in paris or []}
    return [k for k in TYPES if k in offerts]


def proba_ticket(p: np.ndarray, sel: list[int], type_pari: str, lambdas: Optional[list] = None,
                 places: Optional[int] = None, calibration: Optional[list] = None) -> dict:
    """Chances de gain d'un ticket. `sel` = indices des chevaux choisis, dans l'ordre saisi (utile pour les paris
    dans l'ordre joués avec le nombre exact de chevaux). Renvoie la chance de toucher quelque chose et le détail.
    `places` et `calibration` : simple placé seulement, comme sur la fiche du cheval (`probas_place`)."""
    lib, mini, maxi = TYPES[type_pari]
    if not mini <= len(sel) <= maxi:
        return {"libelle": lib, "proba": None,
                "message": f"Ce pari se joue avec {mini if mini == maxi else f'{mini} à {maxi}'} cheval(aux)."}
    if type_pari == "SIMPLE_PLACE":                  # même calcul, donc même chiffre, que la fiche du cheval
        m = places if places is not None else nb_places_payees(len(p))
        x = float(probas_place(p, lambdas, m, calibration)[sel[0]])
        return {"libelle": lib, "proba": x, "detail": [{"gain": f"Dans les {m} premiers" if m > 1 else "Gagnant",
                                                        "proba": x}], "combinaisons": 1}
    o = simuler(p, lambdas, profondeur=min(5, len(p)))
    S = np.zeros(len(p), dtype=bool)
    S[sel] = True
    n = len(sel)

    def dans(k):                         # les k premiers sont tous dans la sélection
        return S[o[:, :k]].all(axis=1) if o.shape[1] >= k else np.zeros(len(o), dtype=bool)

    def ordre_exact(k):                  # arrivée exactement dans l'ordre saisi
        return (o[:, :k] == np.array(sel[:k])).all(axis=1) if o.shape[1] >= k else np.zeros(len(o), dtype=bool)

    lignes: list = []
    if type_pari == "SIMPLE_GAGNANT":
        lignes = [("Gagnant", dans(1))]
    elif type_pari == "COUPLE_GAGNANT":
        lignes = [("Les 2 premiers", dans(2))]
    elif type_pari == "COUPLE_ORDRE":
        lignes = [("Les 2 premiers dans l'ordre", ordre_exact(2) if n == 2 else dans(2))]
    elif type_pari == "COUPLE_PLACE":
        lignes = [("2 chevaux dans les 3 premiers", S[o[:, :3]].sum(axis=1) >= 2)]
    elif type_pari == "DEUX_SUR_QUATRE":
        lignes = [("2 chevaux dans les 4 premiers", S[o[:, :4]].sum(axis=1) >= 2)]
    elif type_pari == "TRIO":
        lignes = [("Les 3 premiers", dans(3))]
    elif type_pari == "TRIO_ORDRE":
        lignes = [("Les 3 premiers dans l'ordre", ordre_exact(3) if n == 3 else dans(3))]
    elif type_pari == "TIERCE":
        lignes = ([("Ordre exact", ordre_exact(3))] if n == 3 else []) + [("Désordre (ou ordre)", dans(3))]
    elif type_pari == "QUARTE_PLUS":
        lignes = ([("Ordre exact", ordre_exact(4))] if n == 4 else []) + [
            ("Désordre (4 premiers)", dans(4)), ("Bonus (3 premiers)", dans(3))]
    elif type_pari == "QUINTE_PLUS":
        lignes = ([("Ordre exact", ordre_exact(5))] if n == 5 else []) + [
            ("Désordre (5 premiers)", dans(5)),
            ("Bonus 4 sur 5 (4 des 5 premiers)", S[o[:, :5]].sum(axis=1) >= 4), ("Bonus 3 (3 premiers)", dans(3))]
    elif type_pari in ("MULTI", "MINI_MULTI"):
        lignes = [("Les 4 premiers", dans(4))]
    elif type_pari == "SUPER_QUATRE":
        lignes = [("Les 4 premiers dans l'ordre", ordre_exact(4) if n == 4 else dans(4))]
    gain = np.zeros(len(o), dtype=bool)
    for _, m_ in lignes:
        gain |= m_
    return {"libelle": lib, "proba": float(gain.mean()),
            "detail": [{"gain": l, "proba": float(m_.mean())} for l, m_ in lignes],
            "combinaisons": nb_combinaisons(type_pari, n)}


def nb_combinaisons(type_pari: str, n: int) -> int:
    """Nombre de combinaisons d'un ticket « combiné » (mise totale = combinaisons × mise de base),
    sauf Multi / Mini Multi dont le prix dépend du nombre de chevaux joués (formules PMU)."""
    k = {"SIMPLE_GAGNANT": 1, "SIMPLE_PLACE": 1, "COUPLE_GAGNANT": 2, "COUPLE_PLACE": 2, "DEUX_SUR_QUATRE": 2,
         "TRIO": 3, "TIERCE": 3, "QUARTE_PLUS": 4, "QUINTE_PLUS": 5, "MULTI": 4, "MINI_MULTI": 4}.get(type_pari)
    if k:
        return comb(n, k)
    k = {"COUPLE_ORDRE": 2, "TRIO_ORDRE": 3, "SUPER_QUATRE": 4}[type_pari]
    if n == k:
        return 1                                     # un seul ordre : celui saisi
    return int(np.prod(range(n - k + 1, n + 1)))     # combiné : tous les ordres possibles
