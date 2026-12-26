import json
import time

from pmutracker import bilan, db, service


def _ajoute_course(cid, depart_ts, definitive=0, arrivee=None, jour="2026-06-01"):
    with db.session() as con:
        con.execute("INSERT INTO courses(course_id, jour, reunion, course, depart_ts, groupe, arrivee, "
                    "arrivee_definitive, libelle, hippodrome) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (cid, jour, 1, 1, depart_ts, "TROT", json.dumps(arrivee or []), definitive, "PRIX TEST", "TEST"))


def test_pas_de_prediction_apres_le_depart(base):
    _ajoute_course("20260601_R1_C1", int(time.time() * 1000) - 60_000)
    assert service.freeze_prediction("20260601_R1_C1", 3) is False
    with db.session() as con:
        assert con.execute("SELECT COUNT(*) FROM predictions").fetchone()[0] == 0


def test_pas_de_prediction_sur_course_terminee(base):
    _ajoute_course("20260601_R1_C2", int(time.time() * 1000) + 600_000, definitive=1)
    assert service.freeze_prediction("20260601_R1_C2", 3) is False


def test_bilan_calcule_les_rendements(base):
    from datetime import date
    jour = date.today().isoformat()
    for i, (modele, favori, gagnant, div) in enumerate([(5, 5, 5, 3.4), (2, 7, 7, 2.0)]):
        cid = f"X_R1_C{i}"
        _ajoute_course(cid, 0, definitive=1, arrivee=[gagnant, 9, 8], jour=jour)
        with db.session() as con:
            con.execute("INSERT INTO predictions VALUES (?,?,?,?,?,?,?,?)", (cid, 0, 3, "t", "{}", modele, favori, None))
            con.execute("INSERT INTO rapports VALUES (?,?,?,?)", (cid, "SIMPLE_GAGNANT", str(gagnant), div))
            con.execute("INSERT INTO rapports VALUES (?,?,?,?)", (cid, "SIMPLE_PLACE", str(gagnant), 1.2))
    b = bilan.bilan(30)
    m, f, v = (b["strategies"][k] for k in ("modele", "favori", "value"))
    assert m["mises"] == 2 and m["taux_gagnant"] == 0.5
    assert abs(m["resultat_euros_sg"] - (3.4 - 1 - 1)) < 1e-9          # +2,40 puis −1
    assert f["taux_gagnant"] == 1.0 and abs(f["resultat_euros_sg"] - (2.4 + 1.0)) < 1e-9
    assert v["mises"] == 0
    assert b["courses_evaluees"] == 2 and b["avertissement"]


def test_decode_musique_lisible():
    lignes = service.decode_musique("1a(25)Dm")
    assert lignes[0].startswith("1er") or "1" in lignes[0]
    assert any("année précédente" in x for x in lignes)


def test_bilan_rang_par_rang_appli_et_favoris(base):
    """Classement figé : appli par chance affichée (modèle, sinon cotes), favoris par cote croissante."""
    from datetime import date
    jour = date.today().isoformat()
    probas = {"1": {"p_modele": 0.40, "p_marche": 0.30, "cote": 3.0}, "2": {"p_modele": 0.30, "p_marche": 0.35, "cote": 2.5},
              "3": {"p_modele": 0.20, "p_marche": 0.20, "cote": 5.0}, "4": {"p_modele": 0.10, "p_marche": 0.15, "cote": 7.0}}
    _ajoute_course("Y_R1_C1", 0, definitive=1, arrivee=[2, 4, 1, 3], jour=jour)
    with db.session() as con:
        con.execute("INSERT INTO predictions VALUES (?,?,?,?,?,?,?,?)", ("Y_R1_C1", 0, 3, "t", json.dumps(probas), 1, 2, None))
    r = bilan.bilan(30)["rangs"]
    appli, fav = r["TROT"]["appli"], r["TOUTES"]["favori"]
    assert [x["rang"] for x in appli] == [1, 2, 3, 4]
    # appli : 1, 2, 3, 4 → le n°2 (cheval 2) gagne ; n°1, n°2, n°4 dans les 3 premiers
    assert [x["gagnant"] for x in appli] == [0, 1, 0, 0] and [x["place"] for x in appli] == [1, 1, 0, 1]
    # favoris : 2 (2,5), 1 (3), 3 (5), 4 (7) → le 1er favori gagne
    assert [x["gagnant"] for x in fav] == [1, 0, 0, 0] and [x["place"] for x in fav] == [1, 1, 0, 1]


def _course_avec_non_partant(cid="20260601_R1_C1"):
    """8 chevaux déclarés, dont 1 non-partant : 7 au départ, 3 places payées."""
    _ajoute_course(cid, 0, definitive=1, arrivee=[1, 2, 3, 4, 5, 6, 7])
    with db.session() as con:
        con.execute("UPDATE courses SET paris=?, discipline='ATTELE' WHERE course_id=?",
                    (json.dumps(["SIMPLE_GAGNANT", "SIMPLE_PLACE"]), cid))
        for n in range(1, 9):
            con.execute("INSERT INTO partants(course_id, num, nom, statut, cote_finale) VALUES (?,?,?,?,?)",
                        (cid, n, f"CHEVAL {n}", "NON_PARTANT" if n == 8 else "PARTANT", 1.5 + n))
    return cid


def test_places_payees_comptent_les_non_partants(base):
    service.invalidate_state()
    cid = _course_avec_non_partant()
    v = service.course_view(cid)
    act = [r for r in v["partants"] if not r["non_partant"]]
    assert len(act) == 7 and v["course"]["places_payees"] == 3
    assert abs(sum(r["p_place"] for r in act) - 3) < 0.01
    # même chiffre sur la fiche, dans les sélections et sur le ticket
    n1 = act[0]
    assert abs(service.ticket_proba(cid, "SIMPLE_PLACE", [n1["num"]])["proba"] - n1["p_place"]) < 1e-4
    sel = next(s for s in service.selections_view(cid)["selections"] if s["titre"] == "Simple placé (base)")
    assert abs(sel["proba"] - n1["p_place"]) < 1e-4 and sel["detail"][0]["gain"] == "Dans les 3 premiers"


def _modele(prouve: bool) -> dict:
    from pmutracker.features import FEATURES
    n = len(FEATURES)
    return {"version": "t", "features": FEATURES, "modeles": {"TROT": {"mu": [0.0] * n, "sd": [1.0] * n, "coef": [-0.5] + [0.0] * (n - 1)}},
            "groupes": {"TROT": {"statut": "adopte", "sous_cotes": {"prouve": prouve}}},
            "places": {"TROT": {"coef": [-0.02, 0.77, -0.095]}}}


def test_badge_sous_cote_masque_tant_que_non_prouve(base, monkeypatch):
    service.invalidate_state()
    cid = _course_avec_non_partant()
    monkeypatch.setattr(service.model, "load", lambda: _modele(False))
    v = service.course_view(cid)
    assert any((r["esperance"] or 0) >= 1.15 for r in v["partants"]) and not any(r["sous_cote"] for r in v["partants"])
    monkeypatch.setattr(service.model, "load", lambda: _modele(True))
    assert any(r["sous_cote"] for r in service.course_view(cid)["partants"])
    assert service.sous_cote_prouve({"groupes": {"TROT": {"statut": "adopte"}}}, "TROT") is False   # ancien modèle
    assert service.sous_cote_prouve(None, "TROT") is False and service.calibration_places(None, "TROT") is None
