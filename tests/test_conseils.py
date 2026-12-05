"""Conseils de jeu et repères outsiders : seulement des informations connues avant le départ, jamais de promesse."""
from datetime import date

from pmutracker import conseils
from pmutracker.features import FeatureBuilder

JOUR = date(2026, 6, 10)


def _fb():
    fb = FeatureBuilder()
    course = {"course_id": "X", "jour": "2026-06-01", "distance": 2100, "groupe": "TROT", "hippodrome_code": "VIN"}
    partants = [{"num": 1, "cheval_id": "H1", "jockey_key": "J1", "entraineur_key": "E1", "position": 2,
                 "statut": "PARTANT", "ferrure": None},
                {"num": 2, "cheval_id": "H2", "jockey_key": "J2", "entraineur_key": "E2", "position": 7,
                 "statut": "PARTANT", "ferrure": None}]
    fb.add_result(course, partants)
    for i in range(10):                                   # entraîneur E2 : 3 victoires sur 10 ce mois-ci
        c = dict(course, course_id=f"Y{i}", jour=f"2026-06-0{i % 9 + 1}")
        fb.add_result(c, [{"num": 1, "cheval_id": f"Z{i}", "entraineur_key": "E2", "position": 1 if i < 3 else 5,
                           "statut": "PARTANT"}, {"num": 2, "cheval_id": f"W{i}", "position": 2, "statut": "PARTANT"}])
    fb.flush_before(JOUR)
    return fb


def test_conseil_selon_confiance():
    assert "simple placé" in conseils.conseil_course("🟢")["texte"]
    assert "pas du tout" in conseils.conseil_course("🔴")["texte"]
    assert conseils.conseil_course(None) is None


def test_pas_de_repere_hors_outsiders():
    fb = _fb()
    assert conseils.reperes({"cheval_id": "H1", "avis": "POSITIF"}, 4.0, fb, JOUR) == []
    assert conseils.reperes({"cheval_id": "H1"}, None, fb, JOUR) == []


def test_tocard_signale_comme_piege():
    r = conseils.reperes({"cheval_id": "H1"}, 80.0, _fb(), JOUR)
    assert [x["type"] for x in r] == ["piege"]


def test_pieges_et_signaux_d_un_outsider():
    fb = _fb()
    surjoue = conseils.reperes({"cheval_id": "H1", "avis": "POSITIF"}, 15.0, fb, JOUR)
    assert {x["court"] for x in surjoue} == {"Avis PMU positif : surjoué", "Placé la dernière fois : surjoué"}
    favorable = conseils.reperes({"cheval_id": "H2", "ferrure": "D4", "cote_reference": 30.0, "entraineur_key": "E2"},
                                 18.0, fb, JOUR)
    assert {x["court"] for x in favorable} == {"Cote en forte baisse", "Déferré pour l’occasion", "Entraîneur en forme"}
    assert all(x["type"] == "signal" for x in favorable)


def test_reperes_ne_modifient_pas_l_etat():
    fb = _fb()
    avant = set(fb.s.entraineurs)
    conseils.reperes({"cheval_id": "INCONNU", "entraineur_key": "NOUVEAU"}, 20.0, fb, JOUR)
    assert set(fb.s.entraineurs) == avant
