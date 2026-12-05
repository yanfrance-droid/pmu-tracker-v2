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


def test_plus_rapides_du_lot_trot_seulement():
    fb = FeatureBuilder()
    course = {"course_id": "R", "jour": "2026-06-01", "distance": 2700, "groupe": "TROT", "hippodrome_code": "VIN"}
    temps = {1: "74500", 2: "73100", 3: "75000", 4: "72900", 5: "73500", 6: None}
    fb.add_result(course, [{"num": n, "cheval_id": f"C{n}", "position": n, "statut": "PARTANT", "red_km": t}
                           for n, t in temps.items()])
    fb.flush_before(JOUR)
    partants = [{"num": n, "cheval_id": f"C{n}", "statut": "PARTANT"} for n in temps]
    assert conseils.plus_rapides(partants, fb, JOUR, "TROT") == {2, 4, 5}
    assert conseils.plus_rapides(partants, fb, JOUR, "PLAT") == set()
    # le repère ne concerne que les outsiders
    assert conseils.reperes(partants[1], 4.0, fb, JOUR, rapide=True) == []
    r = conseils.reperes(partants[1], 15.0, fb, JOUR, rapide=True)
    assert "Parmi les plus rapides du lot" in [x["court"] for x in r]


def test_pari_moins_perdant_sur_le_favori():
    runners = [{"num": 3, "nom": "ALPHA", "rang_marche": 2, "non_partant": False},
               {"num": 7, "nom": "BETA", "rang_marche": 1, "non_partant": False, "p_place": 0.642}]
    r = conseils.pari_moins_perdant(runners, "TROT", 3, ["SIMPLE_GAGNANT", "SIMPLE_PLACE"])
    assert r["num"] == 7 and r["pct_historique"] == 61
    assert "simple placé sur le n°7" in r["texte"] and "64 %" in r["texte"]
    assert conseils.pari_moins_perdant(runners, "TROT", 3, ["SIMPLE_GAGNANT"]) is None     # pas de simple placé
    assert conseils.pari_moins_perdant(runners, "TROT", 1, ["SIMPLE_PLACE"]) is None       # moins de 4 partants


def test_variables_de_vitesse_du_lot():
    fb = FeatureBuilder()
    course = {"course_id": "R", "jour": "2026-06-01", "distance": 2700, "groupe": "TROT", "hippodrome_code": "VIN"}
    temps = {1: "74500", 2: "73100", 3: "75000", 4: None}
    fb.add_result(course, [{"num": n, "cheval_id": f"C{n}", "position": n, "statut": "PARTANT", "red_km": t}
                           for n, t in temps.items()])
    partants = [{"num": n, "cheval_id": f"C{n}", "statut": "PARTANT"} for n in temps]
    f = fb.features({**course, "jour": "2026-06-10"}, partants, {n: 5.0 for n in temps})
    assert f[2]["v_rang"] == 0.0 and f[3]["v_rang"] == 1.0 and f[1]["v_rang"] == 0.5
    assert f[2]["v_ecart"] == -1.4 and f[1]["v_ecart"] == 0.0           # 1'13"1 contre 1'14"5 au milieu du lot
    assert f[4]["v_sans"] == 1.0 and f[2]["v_sans"] == 0.0
    g = fb.features({**course, "jour": "2026-06-10", "groupe": "PLAT"}, partants, {n: 5.0 for n in temps})
    assert all(x["v_sans"] == 0.0 and x["v_rang"] == 0.5 for x in g.values())   # hors trot : sans effet


def test_reperes_de_corde_autostart():
    from pmutracker.features import corde_autostart
    trot_auto = {"groupe": "TROT", "depart_type": "AUTOSTART"}
    assert corde_autostart(trot_auto, 5) == 5
    assert corde_autostart({"groupe": "TROT", "depart_type": None}, 5) is None     # départ volté
    assert corde_autostart({"groupe": "PLAT", "depart_type": "AUTOSTART"}, 5) is None
    fb = _fb()
    favori = {"cheval_id": "H1"}
    assert [r["court"] for r in conseils.reperes(favori, 3.0, fb, JOUR, corde_auto=5)] == ["Bien placé à l’autostart"]
    assert [r["type"] for r in conseils.reperes(favori, 3.0, fb, JOUR, corde_auto=2)] == ["piege"]
    assert conseils.reperes(favori, 3.0, fb, JOUR, corde_auto=8) == []
    r = conseils.reperes(favori, 80.0, fb, JOUR, corde_auto=12)
    assert [x["court"] for x in r] == ["2ᵉ ligne à l’autostart", "Tocard surjoué"]
