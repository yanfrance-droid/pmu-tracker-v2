"""Règles des paris PMU et probabilités d'arrivée."""
import numpy as np
import pytest

from pmutracker import arrivees as a

P = np.array([0.35, 0.2, 0.15, 0.1, 0.08, 0.05, 0.04, 0.03])
P = P / P.sum()


def test_simulation_coherente_avec_les_chances_de_victoire():
    o = a.simuler(P)
    freq = np.bincount(o[:, 0], minlength=len(P)) / len(o)
    assert np.allclose(freq, P, atol=0.01)
    assert all(len(set(r)) == len(r) for r in o[:200])          # jamais deux fois le même cheval


def test_place_somme_egale_au_nombre_de_places():
    pp = a.probas_place(P)
    assert abs(pp.sum() - 3) < 1e-9 and (np.diff(pp) <= 1e-3).all()
    assert abs(a.probas_place(P[:6] / P[:6].sum()).sum() - 2) < 1e-9     # 4 à 7 partants : 2 places


def test_nb_places_payees():
    assert [a.nb_places_payees(n) for n in (3, 4, 7, 8, 18)] == [1, 2, 2, 3, 3]


def test_inclusions_logiques():
    q = a.proba_ticket(P, [0, 1, 2, 3, 4], "QUINTE_PLUS")
    d = {x["gain"]: x["proba"] for x in q["detail"]}
    assert d["Ordre exact"] <= d["Désordre (5 premiers)"] <= d["Bonus 4 (4 premiers)"] <= d["Bonus 3 (3 premiers)"]
    assert q["proba"] == d["Bonus 3 (3 premiers)"]
    cg = a.proba_ticket(P, [0, 1], "COUPLE_GAGNANT")["proba"]
    co = a.proba_ticket(P, [0, 1], "COUPLE_ORDRE")["proba"]
    cp = a.proba_ticket(P, [0, 1], "COUPLE_PLACE")["proba"]
    dsq = a.proba_ticket(P, [0, 1], "DEUX_SUR_QUATRE")["proba"]
    assert co < cg < cp < dsq


def test_couple_ordre_exact_harville():
    lam = [1, 1, 1, 1, 1]                                        # Harville pur : formule fermée
    attendu = P[0] * P[1] / (1 - P[0])
    assert abs(a.proba_ticket(P, [0, 1], "COUPLE_ORDRE", lam)["proba"] - attendu) < 0.006


def test_nombre_de_chevaux_et_combinaisons():
    assert a.proba_ticket(P, [0, 1], "TIERCE")["proba"] is None
    assert a.proba_ticket(P, list(range(8)), "MULTI")["proba"] is None            # Multi : 7 chevaux maxi
    assert a.nb_combinaisons("QUINTE_PLUS", 6) == 6
    assert a.nb_combinaisons("MULTI", 5) == 5
    assert a.nb_combinaisons("COUPLE_ORDRE", 2) == 1 and a.nb_combinaisons("COUPLE_ORDRE", 3) == 6
    assert a.nb_combinaisons("SUPER_QUATRE", 4) == 1


def test_paris_proposes():
    assert a.paris_proposes(["E_QUINTE_PLUS", "SIMPLE_GAGNANT_INTERNATIONAL", "REPORT_PLUS", "E_SUPER_PICK5"]) == \
        ["SIMPLE_GAGNANT", "QUINTE_PLUS"]


@pytest.mark.parametrize("t", list(a.TYPES))
def test_tous_les_types_repondent(t):
    lib, mini, _ = a.TYPES[t]
    r = a.proba_ticket(P, list(range(mini)), t)
    assert 0 < r["proba"] < 1 and r["libelle"] == lib
