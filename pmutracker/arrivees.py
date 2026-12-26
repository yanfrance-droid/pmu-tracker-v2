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


def nb_places_payees(nb_partants: int) -> int:
    """Simple placé PMU : 3 places à partir de 8 partants, 2 places de 4 à 7 partants."""
    return 3 if nb_partants >= 8 else 2 if nb_partants >= 4 else 1


def probas_place(p: np.ndarray, lambdas: Optional[list] = None, ordres: Optional[np.ndarray] = None) -> np.ndarray:
    m = nb_places_payees(len(p))
    o = ordres if ordres is not None else simuler(p, lambdas, profondeur=m)
    top = o[:, :m]
    return np.array([(top == i).any(axis=1).mean() for i in range(len(p))])


# ------------------------------------------------------------------ tickets

# Codes = ceux de l'API PMU (sans préfixe E_ ni suffixe _INTERNATIONAL).
# (libellé, nb mini, nb maxi de chevaux) — règles PMU :
TYPES = {
    "SIMPLE_GAGNANT": ("Simple gagnant", 1, 1),     # le 1er
    "SIMPLE_PLACE": ("Simple placé", 1, 1),         # dans les 3 premiers (2 premiers si 4 à 7 partants)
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


def proba_ticket(p: np.ndarray, sel: list[int], type_pari: str, lambdas: Optional[list] = None) -> dict:
    """Chances de gain d'un ticket. `sel` = indices des chevaux choisis, dans l'ordre saisi (utile pour les paris
    dans l'ordre joués avec le nombre exact de chevaux). Renvoie la chance de toucher quelque chose et le détail."""
    lib, mini, maxi = TYPES[type_pari]
    if not mini <= len(sel) <= maxi:
        return {"libelle": lib, "proba": None,
                "message": f"Ce pari se joue avec {mini if mini == maxi else f'{mini} à {maxi}'} cheval(aux)."}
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
    elif type_pari == "SIMPLE_PLACE":
        m = nb_places_payees(len(p))
        lignes = [(f"Dans les {m} premiers", S[o[:, :m]].any(axis=1))]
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
