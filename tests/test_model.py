import numpy as np

from pmutracker import model


def test_sans_modele_probas_du_marche():
    feats = {1: {}, 2: {}, 3: {}}
    out = model.predict(None, "TROT", feats, {1: 2.0, 2: 4.0, 3: 4.0})
    p = {n: v["p_marche"] for n, v in out.items()}
    assert abs(sum(p.values()) - 1) < 1e-9
    assert p[1] > p[2] == p[3]
    assert all(v["p_modele"] is None for v in out.values())


def test_softmax_somme_1():
    p = model._softmax(np.array([1.0, 2.0, 3.0]))
    assert abs(p.sum() - 1) < 1e-12 and p.argmax() == 2


# ------------------------------------------------------------------ note historique (sans la cote)
from pmutracker.features import FEATURES, FEATURES_SANS_MARCHE


def _echantillons(n=400, seed=1):
    """Courses synthétiques : le gagnant est celui qui a la meilleure forme (h_forme), la cote est du bruit."""
    rng = np.random.default_rng(seed)
    i_forme, i_marche = FEATURES.index("h_forme"), FEATURES.index("log_p_marche")
    out = []
    for k in range(n):
        X = rng.normal(size=(8, len(FEATURES)))
        cotes = rng.uniform(2, 30, 8)
        X[:, i_marche] = np.log((1 / cotes) / (1 / cotes).sum())
        ordre = list(np.argsort(-(X[:, i_forme] * 3 + rng.normal(size=8))))
        nums = list(range(1, 9))
        out.append(model.Sample(f"c{k}", f"2026-01-{k % 28 + 1:02d}", "TROT", "FRA", nums, X, cotes, int(ordre[0]),
                                {}, {}, tuple(nums[i] for i in ordre[:3])))
    return out


def test_note_historique_sans_la_cote():
    assert "log_p_marche" not in FEATURES_SANS_MARCHE and "mouvement_cote" not in FEATURES_SANS_MARCHE
    h = model.note_historique(_echantillons(), verbose=False)
    g = h["groupes"]["TROT"]
    assert g["statut"] == "ok" and len(g["coef"]) == len(FEATURES_SANS_MARCHE)
    assert g["gagnant_historique"] > g["gagnant_favori"]        # ici la cote ne sait rien, l'historique si
    assert 0 <= g["place_historique"] <= 1
    assert h["groupes"]["PLAT"]["statut"] == "donnees_insuffisantes"


def test_predict_historique_ignore_la_cote():
    mod = {"historique": model.note_historique(_echantillons(), verbose=False)}
    feats = {n: {f: 0.0 for f in FEATURES} for n in (1, 2, 3)}
    feats[2]["h_forme"] = 2.0
    p1 = model.predict_historique(mod, "TROT", feats)
    for n in feats:
        feats[n]["log_p_marche"] = -5.0 if n == 2 else -0.1
        feats[n]["mouvement_cote"] = 2.0 if n == 1 else -2.0
    p2 = model.predict_historique(mod, "TROT", feats)
    assert abs(sum(p1.values()) - 1) < 1e-9 and max(p1, key=p1.get) == 2
    assert p1 == p2
    assert model.predict_historique(None, "TROT", feats) == {}
    assert model.predict_historique(mod, "PLAT", feats) == {}
