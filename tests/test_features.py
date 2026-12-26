"""Le point le plus important : aucune information du jour même (ni du futur) ne doit fuiter."""
from pmutracker.features import FEATURES, FeatureBuilder


def _course(jour, cid="X"):
    return {"course_id": cid, "jour": jour, "distance": 2100, "groupe": "TROT", "hippodrome_code": "VIN"}


def _partants(gagnant_num):
    return [{"num": n, "cheval_id": f"H{n}", "jockey_key": f"J{n}", "entraineur_key": f"E{n}",
             "position": (1 if n == gagnant_num else n + 1), "statut": "PARTANT", "musique": "1a2a",
             "nb_courses": 10, "gains_carriere": 10000} for n in (1, 2, 3)]


def test_resultat_du_jour_invisible_le_jour_meme():
    fb = FeatureBuilder()
    fb.add_result(_course("2026-06-01"), _partants(1))
    f = fb.features(_course("2026-06-01", "Y"), _partants(2), {1: 2.0, 2: 3.0, 3: 6.0})
    assert fb.s.chevaux["H1"] == [] or len(fb.s.chevaux["H1"]) == 0
    assert set(f) == {1, 2, 3}


def test_resultat_visible_le_lendemain():
    fb = FeatureBuilder()
    fb.add_result(_course("2026-06-01"), _partants(1))
    fb.features(_course("2026-06-02", "Y"), _partants(2), {1: 2.0, 2: 3.0, 3: 6.0})
    assert len(fb.s.chevaux["H1"]) == 1 and fb.s.chevaux["H1"][0].gagne


def test_toutes_les_variables_presentes_et_finies():
    import math
    fb = FeatureBuilder()
    f = fb.features(_course("2026-06-02"), _partants(2), {1: 2.0, 2: 3.0, 3: 6.0})
    for n, v in f.items():
        for k in FEATURES:
            assert k in v, k
            assert math.isfinite(v[k]), (n, k, v[k])


def test_aucune_variable_post_course():
    # 'h_incidents' / 'mus_incidents' = incidents des courses PASSÉES : autorisé.
    interdits = {"ordre_arrivee", "arrivee", "position", "temps", "red_km", "incident", "rapport", "dividende"}
    assert not interdits & set(FEATURES)


def test_premier_d4():
    from pmutracker.features import premier_d4
    assert premier_d4("D4", [None, "DA"]) is True          # jamais D4 avant : 1re fois
    assert premier_d4("D4", [None, "D4"]) is False         # déjà vu D4
    assert premier_d4("D4", []) is False                   # aucun passé connu : on ne sait pas
    assert premier_d4("DA", [None]) is False


def test_ferrure_dans_les_variables():
    fb = FeatureBuilder()
    ps = _partants(1)
    for p in ps:
        p["ferrure"] = None
    fb.add_result(_course("2026-06-01"), ps)
    today = _partants(2)
    today[0]["ferrure"] = "D4"     # cheval 1 : déferré pour la 1re fois
    today[1]["ferrure"] = "DP"     # cheval 2 : déferré partiel
    f = fb.features(_course("2026-06-02", "Y"), today, {1: 2.0, 2: 3.0, 3: 6.0})
    assert f[1]["premier_d4"] == 1.0 and f[1]["d4"] == 1.0
    assert f[2]["d_partiel"] == 1.0 and f[2]["premier_d4"] == 0.0
    assert f[3]["d4"] == f[3]["d_partiel"] == 0.0


def test_mouvement_de_cote():
    fb = FeatureBuilder()
    ps = _partants(1)
    ps[0]["cote_reference"] = 10.0      # référence 10 -> 5 maintenant : cheval joué
    ps[1]["cote_reference"] = 3.0       # 3 -> 6 : délaissé
    f = fb.features(_course("2026-06-02"), ps, {1: 5.0, 2: 6.0, 3: 6.0})
    assert f[1]["mouvement_cote"] > 0.6 and f[2]["mouvement_cote"] < -0.6 and f[3]["mouvement_cote"] == 0.0


def test_femelle_face_aux_males():
    fb = FeatureBuilder()
    ps = _partants(1)
    ps[0]["sexe"], ps[1]["sexe"], ps[2]["sexe"] = "F", "H", "F"
    f = fb.features(_course("2026-06-01"), ps, {1: 2.0, 2: 3.0, 3: 6.0})
    assert f[1]["fem_males"] == 1.0 and f[3]["fem_males"] == 1.0 and f[2]["fem_males"] == 0.0
    ps[1]["sexe"] = "F"                                          # course entre femelles
    f = fb.features(_course("2026-06-01", "Z"), ps, {1: 2.0, 2: 3.0, 3: 6.0})
    assert all(f[n]["fem_males"] == 0.0 for n in (1, 2, 3))
