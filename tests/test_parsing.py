from datetime import date

from pmutracker.parsing import course_id, normalise_nom, parse_musique, parse_partants, parse_rapports


def test_course_id():
    assert course_id(date(2026, 12, 4), 1, 4) == "20261204_R1_C4"


def test_normalise_nom_variantes():
    assert normalise_nom("C.DEMURO") == normalise_nom("C. DEMURO") == normalise_nom("c demuro") == "C DEMURO"
    assert normalise_nom("Écurie Élan (S)") == "ECURIE ELAN"
    assert normalise_nom("") is None and normalise_nom(None) is None


def test_musique_annees_et_codes():
    perfs = parse_musique("Da7a2a(25)3a0a")
    assert [p.code for p in perfs] == ["D", "7", "2", "3", "0"]
    assert [p.annees_avant for p in perfs] == [0, 0, 0, 1, 1]
    assert perfs[0].place is None            # disqualifié
    assert perfs[4].place == 10              # 0 = au-delà de la 9e place
    assert all(p.discipline == "a" for p in perfs)


def test_musique_vide():
    assert parse_musique(None) == [] and parse_musique("-") == []


def test_partants_champs_cles():
    part = {"participants": [{
        "numPmu": 5, "nom": "THE FLYING EAGLE", "idCheval": "X1", "driver": "G. GELORMINI", "entraineur": "R. BERGH",
        "nombreCourses": 20, "nombreVictoires": 4, "nombrePlaces": 12, "nombrePlacesSecond": 3,
        "nombrePlacesTroisieme": 2, "gainsParticipant": {"gainsCarriere": 1234500, "gainsAnneeEnCours": 50000},
        "dernierRapportDirect": {"rapport": 5.3}, "ordreArrivee": 3, "statut": "PARTANT"}]}
    egag = {"rapportsParticipant": [{"numPmu": 5, "rapportDirect": 5.0, "rapportReference": 6.1}]}
    r = parse_partants(part, egag, "C")[0]
    assert r["nb_2e"] == 3 and r["nb_3e"] == 2           # podium ≠ nombrePlaces
    assert r["gains_carriere"] == 12345.0 and r["gains_annee"] == 500.0
    assert r["cote_finale_tabac"] == 5.3
    assert r["position"] == 3 and r["jockey_key"] == "G GELORMINI"


def test_rapports_centimes_vers_euros():
    defs = [{"typePari": "SIMPLE_GAGNANT", "rapports": [{"combinaison": "5", "dividendePourUnEuro": 340}]}]
    assert parse_rapports(defs, "C") == [
        {"course_id": "C", "type_pari": "SIMPLE_GAGNANT", "combinaison": "5", "dividende_1e": 3.4}]
