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
