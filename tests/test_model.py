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
from pmutracker.features import COLONNES, FEATURES, FEATURES_HISTORIQUE, FEATURES_SANS_MARCHE, VARIABLES_VITESSE


def _echantillons(n=400, seed=1):
    """Courses synthétiques : le gagnant est celui qui a la meilleure forme (h_forme), la cote est du bruit."""
    rng = np.random.default_rng(seed)
    i_forme, i_marche = COLONNES.index("h_forme"), COLONNES.index("log_p_marche")
    out = []
    for k in range(n):
        X = rng.normal(size=(8, len(COLONNES)))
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
    assert g["statut"] == "ok" and len(FEATURES_HISTORIQUE) == len(FEATURES_SANS_MARCHE) + 7
    assert len(g["coef"]) == len(g["features"]) and g["features"][:len(FEATURES_HISTORIQUE)] == FEATURES_HISTORIQUE
    assert g["gagnant_historique"] > g["gagnant_favori"]        # ici la cote ne sait rien, l'historique si
    assert 0 <= g["place_historique"] <= 1
    assert h["groupes"]["PLAT"]["statut"] == "donnees_insuffisantes"


def test_predict_historique_ignore_la_cote():
    mod = {"historique": model.note_historique(_echantillons(), verbose=False)}
    feats = {n: {f: 0.0 for f in COLONNES} for n in (1, 2, 3)}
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


def test_vitesse_dans_la_note_historique_pas_dans_le_calcul_des_chances():
    assert set(VARIABLES_VITESSE) <= set(FEATURES_HISTORIQUE)
    assert not set(VARIABLES_VITESSE) & set(FEATURES)                 # le calcul des chances (avec la cote) est inchangé
    assert COLONNES[:len(FEATURES)] == FEATURES


def test_ancien_modele_historique_toujours_lisible():
    """Un modèle entraîné avant la vitesse (liste de variables plus courte) reste utilisable jusqu'au réentraînement."""
    S = _echantillons()
    cols = [COLONNES.index(f) for f in FEATURES_SANS_MARCHE]
    mu, sd = model._standardise(S, cols)
    ancien = {"historique": {"features": FEATURES_SANS_MARCHE, "groupes": {"TROT": {
        "statut": "ok", "mu": mu.tolist(), "sd": sd.tolist(), "coef": model.fit(S, cols, mu, sd).tolist()}}}}
    feats = {n: {f: 0.0 for f in COLONNES} for n in (1, 2, 3)}
    feats[3]["h_forme"] = 2.0
    p = model.predict_historique(ancien, "TROT", feats)
    assert max(p, key=p.get) == 3


def _courses_trot(vitesse_utile: bool, n=1500, seed=3):
    """Courses de trot synthétiques : le gagnant dépend de la cote et, si `vitesse_utile`, du chrono (v_ecart)."""
    rng = np.random.default_rng(seed)
    i_m, i_v = COLONNES.index("log_p_marche"), COLONNES.index("v_ecart")
    out = []
    for k in range(n):
        X = np.zeros((8, len(COLONNES)))
        force = rng.normal(size=8)
        cotes = np.exp(-force + rng.normal(scale=0.5, size=8)) * 8 + 1.2
        X[:, i_m] = np.log((1 / cotes) / (1 / cotes).sum())
        X[:, i_v] = rng.normal(size=8)
        score = force + (-1.2 * X[:, i_v] if vitesse_utile else 0) + rng.gumbel(size=8)
        ordre = list(np.argsort(-score))
        nums = list(range(1, 9))
        out.append(model.Sample(f"t{k}", f"2026-{k // 150 + 1:02d}-{k % 28 + 1:02d}", "TROT", "FRA", nums, X, cotes,
                                int(ordre[0]), {}, {}, tuple(nums[i] for i in ordre[:3])))
    return out


def _entrainer(monkeypatch, samples):
    from pmutracker import arrivees
    monkeypatch.setattr(model, "build_samples", lambda con: samples)
    monkeypatch.setattr(arrivees, "calibrer", lambda con: {})
    return model.train_and_validate(None, verbose=False)


def test_variante_vitesse_retenue_si_elle_fait_mieux(monkeypatch):
    r = _entrainer(monkeypatch, _courses_trot(True))
    g = r["groupes"]["TROT"]
    va = {v["nom"]: v for v in g["variantes"]}
    assert va["vitesse"]["retenue"] and va["vitesse"]["ic95"][0] > 0
    assert not va["corde"]["retenue"]                           # colonnes de corde vides : rien à gagner
    assert g["statut"] == "adopte" and "v_ecart" in g["features"] and "v_ecart" in r["modeles"]["TROT"]["features"]
    feats = {n: {f: 0.0 for f in COLONNES} for n in (1, 2, 3)}
    feats[2]["v_ecart"] = -2.0                                  # le plus rapide
    p = model.predict(r, "TROT", feats, {1: 4.0, 2: 4.0, 3: 4.0})
    assert max(p, key=lambda n: p[n]["p_modele"]) == 2


def test_variante_vitesse_ecartee_si_elle_napporte_rien(monkeypatch):
    r = _entrainer(monkeypatch, _courses_trot(False))
    g = r["groupes"]["TROT"]
    assert not any(v["retenue"] for v in g["variantes"])
    assert g["features"] == FEATURES and not set(VARIABLES_VITESSE) & set(g["coefficients"])


def test_variante_corde_retenue_apres_la_vitesse(monkeypatch):
    """Les variantes s'enchaînent : la corde est testée contre le calcul déjà retenu (ici avec la vitesse)."""
    S = _courses_trot(True, seed=5)
    rng = np.random.default_rng(9)
    i_c = COLONNES.index("ca_4_6")
    for s in S:                                                 # le n°4-6 gagne plus souvent que sa cote ne le dit
        s.X[:, i_c] = (rng.random(len(s.nums)) < 0.3).astype(float)
        if rng.random() < 0.35:
            k = int(np.argmax(s.X[:, i_c] + rng.random(len(s.nums)) * 0.1))
            s.gagnant = k
    g = _entrainer(monkeypatch, S)["groupes"]["TROT"]
    assert [v["nom"] for v in g["variantes"]] == ["vitesse", "corde", "ferrure"]
    assert g["variantes"][1]["retenue"] and "ca_4_6" in g["features"]


def test_ancien_modele_sans_variables_par_discipline():
    """Modèle enregistré avant la 2.0.26 : pas de « features » par discipline, on prend la liste globale."""
    mod = {"features": FEATURES, "modeles": {"TROT": {"mu": [0.0] * len(FEATURES), "sd": [1.0] * len(FEATURES),
                                                      "coef": [1.0] + [0.0] * (len(FEATURES) - 1)}}}
    feats = {n: {f: 0.0 for f in COLONNES} for n in (1, 2)}
    feats[1]["log_p_marche"] = 1.0
    p = model.predict(mod, "TROT", feats, {1: 2.0, 2: 3.0})
    assert p[1]["p_modele"] > p[2]["p_modele"]


def _echantillons_sexe(utile: bool, n=1500, seed=11):
    """Comme _echantillons, avec des femelles face aux mâles qui gagnent moins souvent si `utile`."""
    rng = np.random.default_rng(seed)
    i_forme, i_f = COLONNES.index("h_forme"), COLONNES.index("fem_males")
    out = []
    for k in range(n):
        X = np.zeros((8, len(COLONNES)))
        X[:, i_forme] = rng.normal(size=8)
        X[:, i_f] = (rng.random(8) < 0.3).astype(float)
        cotes = rng.uniform(2, 30, 8)
        score = X[:, i_forme] * 2 - (1.5 * X[:, i_f] if utile else 0) + rng.gumbel(size=8)
        ordre = list(np.argsort(-score))
        nums = list(range(1, 9))
        out.append(model.Sample(f"s{k}", f"2026-{k // 150 + 1:02d}-{k % 28 + 1:02d}", "PLAT", "FRA", nums, X, cotes,
                                int(ordre[0]), {}, {}, tuple(nums[i] for i in ordre[:3])))
    return out


def test_note_historique_garde_le_sexe_seulement_si_plus_value():
    g = model.note_historique(_echantillons_sexe(True), verbose=False)["groupes"]["PLAT"]
    assert g["variantes"][0]["nom"] == "sexe" and g["variantes"][0]["retenue"] and "fem_males" in g["features"]
    mod = {"historique": {"features": FEATURES_HISTORIQUE, "groupes": {"PLAT": g}}}
    feats = {n: {f: 0.0 for f in COLONNES} for n in (1, 2)}
    feats[1]["fem_males"] = 1.0
    p = model.predict_historique(mod, "PLAT", feats)
    assert p[2] > p[1]                                          # la femelle face aux mâles est moins bien notée
    g = model.note_historique(_echantillons_sexe(False), verbose=False)["groupes"]["PLAT"]
    assert not g["variantes"][0]["retenue"] and g["features"] == FEATURES_HISTORIQUE       # pas de plus-value : poubelle


def test_rangs_gagnant_et_place_par_rang():
    s = model.Sample("c", "2026-01-01", "TROT", None, [1, 2, 3, 4, 5], np.zeros((5, 1)), np.array([2.0, 3, 4, 8, 9]),
                     2, {}, {}, (3, 1, 5))
    r = model.rangs([s], [np.array([0.1, 0.4, 0.3, 0.15, 0.05])])          # classement : 2, 3, 4, 1, 5
    assert [x["gagnant"] for x in r["rangs"]] == [0.0, 1.0, 0.0, 0.0]
    assert [x["place"] for x in r["rangs"]] == [0.0, 1.0, 0.0, 1.0]
    assert r["hasard_gagnant"] == 0.2 and abs(r["hasard_place"] - 0.6) < 1e-9


def test_examen_donne_les_rangs_appli_favoris_historique():
    h = model.note_historique(_echantillons(), verbose=False)["groupes"]["TROT"]
    assert len(h["rangs_historique"]["rangs"]) == model.RANGS
    test = _echantillons()[:50]
    ev = model.evaluate(test, [np.ones(len(s.nums)) / len(s.nums) for s in test])
    assert ev["rangs_modele"]["courses"] == 50 and len(ev["rangs_favori"]["rangs"]) == 4


def _course_sous_cotee(k: int, gagne: bool):
    """Le cheval 1 est annoncé à 40 % à la cote de 5 (chance × cote = 2) ; dividende 5 s'il gagne."""
    return model.Sample(f"v{k}", "2026-01-01", "TROT", None, [1, 2, 3], np.zeros((3, 1)), np.array([5.0, 2.0, 2.5]),
                        0 if gagne else 1, {1: 5.0} if gagne else {2: 2.0}, {}, (1, 2, 3))


def test_sous_cote_prouve_seulement_si_rendement_sur():
    p = np.array([0.4, 0.35, 0.25])
    def mesure(n, un_sur):
        S = [_course_sous_cotee(k, k % un_sur == 0) for k in range(n)]
        return model.sous_cotes(S, [p] * n)
    bon = mesure(600, 3)                                         # gagne 1 fois sur 3 à 5 contre 1 : +67 %
    assert bon["prouve"] and bon["chevaux"] == 600 and abs(bon["annonce"] - 0.4) < 1e-9 and bon["ic95"][0] > 0
    assert not mesure(600, 5)["prouve"]                          # 1 fois sur 5 : à l'équilibre, rien de prouvé
    assert not mesure(100, 3)["prouve"]                          # trop peu de chevaux
    assert model.sous_cotes([], []) ["prouve"] is False


def test_entrainement_calibre_les_places(monkeypatch):
    r = _entrainer(monkeypatch, _courses_trot(False))
    assert set(r["places"]["TROT"]) >= {"retenue", "coef", "coef_validation"} and "sous_cotes" in r["groupes"]["TROT"]
