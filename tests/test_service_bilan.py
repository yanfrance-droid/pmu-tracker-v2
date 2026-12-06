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


def test_choix_historique_hors_des_3_favoris():
    p = lambda h, c: {"p_historique": h, "cote": c}
    # n°1 historique = cheval 5, 5e cote → retenu
    assert bilan.choix_historique({"1": p(.1, 2), "2": p(.1, 3), "3": p(.1, 4), "4": p(.1, 6), "5": p(.6, 9)}) == (True, 5)
    # n°1 historique = 3e favori → pas retenu, mais course comptée
    assert bilan.choix_historique({"1": p(.1, 2), "2": p(.1, 3), "3": p(.7, 4), "4": p(.1, 6)}) == (True, None)
    # anciens pronostics sans note historique → course non comptée
    assert bilan.choix_historique({"1": {"cote": 2}, "2": {"cote": 3}, "3": {"cote": 4}}) == (False, None)


def test_bilan_suit_la_piste_historique(base):
    from datetime import date
    jour = date.today().isoformat()
    p = lambda h, c: {"p_modele": None, "p_marche": 1 / c, "cote": c, "p_historique": h}
    probas = {"1": p(.1, 2), "2": p(.1, 3), "3": p(.1, 4), "4": p(.1, 6), "5": p(.6, 9)}
    _ajoute_course("Z_R1_C1", 0, definitive=1, arrivee=[5, 1, 2], jour=jour)
    with db.session() as con:
        con.execute("INSERT INTO predictions VALUES (?,?,?,?,?,?,?,?)", ("Z_R1_C1", 0, 3, "t", json.dumps(probas), 1, 1, None))
        con.execute("INSERT INTO rapports(course_id, type_pari, combinaison, dividende_1e) VALUES ('Z_R1_C1','SIMPLE_GAGNANT','5',9.5)")
        con.execute("INSERT INTO rapports(course_id, type_pari, combinaison, dividende_1e) VALUES ('Z_R1_C1','SIMPLE_PLACE','5',2.5)")
    h = bilan.bilan(30)["strategies"]["historique"]
    assert h["mises"] == 1 and h["taux_gagnant"] == 1 and h["courses_suivies"] == 1
    assert abs(h["roi_simple_gagnant"] - 8.5) < 1e-9
