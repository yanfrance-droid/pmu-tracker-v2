"""Suivi des sélections : gains calculés sur les vrais rapports du Quinté+ du 03/12/2026 (arrivée 4-12-6-11-8)."""
import json

import pytest

from pmutracker import db, parsing, suivi

DEFS = [
    {"typePari": "SIMPLE_GAGNANT", "rapports": [{"rangCombinaisonPayable": 1, "libelle": "Simple Gagnant", "combinaison": "4", "dividendePourUnEuro": 200}]},
    {"typePari": "SIMPLE_PLACE", "rapports": [
        {"rangCombinaisonPayable": 1, "libelle": "Simple Placé", "combinaison": "4", "dividendePourUnEuro": 120},
        {"rangCombinaisonPayable": 2, "libelle": "Simple Placé", "combinaison": "12", "dividendePourUnEuro": 160},
        {"rangCombinaisonPayable": 3, "libelle": "Simple Placé", "combinaison": "6", "dividendePourUnEuro": 150}]},
    {"typePari": "COUPLE_GAGNANT", "rapports": [
        {"rangCombinaisonPayable": 1, "libelle": "Couplé Gagnant", "combinaison": "4-12", "dividendePourUnEuro": 630},
        {"rangCombinaisonPayable": 2, "libelle": "Couplé Gagnant 1 NP", "combinaison": "4-NP", "dividendePourUnEuro": 220}]},
    {"typePari": "COUPLE_PLACE", "rapports": [
        {"rangCombinaisonPayable": 1, "libelle": "Couplé Placé", "combinaison": "4-12", "dividendePourUnEuro": 250},
        {"rangCombinaisonPayable": 2, "libelle": "Couplé Placé", "combinaison": "4-6", "dividendePourUnEuro": 220},
        {"rangCombinaisonPayable": 3, "libelle": "Couplé Placé", "combinaison": "12-6", "dividendePourUnEuro": 310}]},
    {"typePari": "DEUX_SUR_QUATRE", "rapports": [
        {"rangCombinaisonPayable": 1, "libelle": "2sur4", "combinaison": c, "dividendePourUnEuro": 150}
        for c in ("4-12", "4-6", "4-11", "12-6", "12-11", "6-11")]},
    {"typePari": "MULTI", "rapports": [
        {"rangCombinaisonPayable": i, "libelle": f"Multi en {k}", "combinaison": "4-12-6-11", "dividendePourUnEuro": d}
        for i, (k, d) in enumerate(((4, 2760), (5, 630), (6, 270), (7, 170)), 1)]},
    {"typePari": "TIERCE", "rapports": [
        {"rangCombinaisonPayable": 1, "libelle": "Tiercé Ordre", "combinaison": "4-12-6", "dividendePourUnEuro": 1710},
        {"rangCombinaisonPayable": 2, "libelle": "Tiercé Désordre", "combinaison": "4-12-6", "dividendePourUnEuro": 290},
        {"rangCombinaisonPayable": 3, "libelle": "Tiercé 1 NP", "combinaison": "4-12-NP", "dividendePourUnEuro": 170}]},
    {"typePari": "QUARTE_PLUS", "rapports": [
        {"rangCombinaisonPayable": 1, "libelle": "Quarté+ Ordre", "combinaison": "4-12-6-11", "dividendePourUnEuro": 7350},
        {"rangCombinaisonPayable": 2, "libelle": "Quarté+ Désordre", "combinaison": "4-12-6-11", "dividendePourUnEuro": 520},
        {"rangCombinaisonPayable": 3, "libelle": "Bonus", "combinaison": "4-12-6", "dividendePourUnEuro": 130}]},
    {"typePari": "QUINTE_PLUS", "rapports": [
        {"rangCombinaisonPayable": 1, "libelle": "Quinté+ Ordre", "combinaison": "4-12-6-11-8", "dividendePourUnEuro": 17030},
        {"rangCombinaisonPayable": 2, "libelle": "Quinté+ Désordre", "combinaison": "4-12-6-11-8", "dividendePourUnEuro": 280},
        *[{"rangCombinaisonPayable": 3, "libelle": "Bonus 4sur5", "combinaison": c, "dividendePourUnEuro": 110}
          for c in ("4-12-6-11", "4-12-6-8", "4-12-11-8", "4-6-11-8", "12-6-11-8")],
        {"rangCombinaisonPayable": 4, "libelle": "Bonus 3", "combinaison": "4-12-6", "dividendePourUnEuro": 110}]},
    {"typePari": "COUPLE_ORDRE", "rapports": [
        {"rangCombinaisonPayable": 1, "libelle": "Couplé Ordre", "combinaison": "4-12", "dividendePourUnEuro": 1200}]},
]
RAPS = parsing.parse_rapports_detail(DEFS, "C")


def test_aucun_rapport_ecrase():
    multi = [r for r in RAPS if r["type_pari"] == "MULTI"]
    assert len(multi) == 4 and len({r["rang"] for r in multi}) == 4
    q = [r for r in RAPS if r["type_pari"] == "QUINTE_PLUS" and r["combinaison"] == "4-12-6-11-8"]
    assert sorted(r["dividende_1e"] for r in q) == [2.8, 170.3]


@pytest.mark.parametrize("type_pari, nums, mise, gain", [
    ("SIMPLE_GAGNANT", [4], 1, 2.0),
    ("SIMPLE_GAGNANT", [12], 1, 0.0),
    ("SIMPLE_PLACE", [6], 1, 1.5),
    ("COUPLE_GAGNANT", [4, 12], 1, 6.3),
    ("COUPLE_GAGNANT", [4, 6], 1, 0.0),          # la ligne « 1 NP » ne paie pas une paire de partants
    ("COUPLE_PLACE", [12, 6], 1, 3.1),
    ("DEUX_SUR_QUATRE", [4, 12, 6], 3, 4.5),     # 3 paires, toutes dans les 4 premiers
    ("TIERCE", [4, 12, 6, 11, 8], 10, 17.1),     # ordre (notre classement = l'arrivée)
    ("TIERCE", [12, 4, 6, 11, 8], 10, 2.9),      # désordre
    ("QUARTE_PLUS", [4, 12, 6, 11, 8, 1], 15, 76.1),            # ordre 73,50 + 2 bonus 1,30
    ("QUINTE_PLUS", [4, 12, 6, 11, 8, 1, 2, 3], 56, 190.1),     # ordre 170,30 + 15 bonus 4 + 3 bonus 3
    ("MULTI", [4, 12, 6, 11], 1, 27.6),
    ("MULTI", [4, 12, 6, 11, 1], 1, 6.3),        # Multi en 5 : rapport « en 5 », pas « en 4 »
    ("MULTI", [4, 12, 6, 1, 2], 1, 0.0),
    ("COUPLE_ORDRE", [4, 12], 1, 12.0),
    ("COUPLE_ORDRE", [12, 4], 1, 0.0),           # bon couple, mauvais ordre
])
def test_evaluer(type_pari, nums, mise, gain):
    ev = suivi.evaluer(type_pari, nums, RAPS)
    assert ev["mise"] == mise and ev["gain"] == pytest.approx(gain) and ev["touche"] == (gain > 0)


def test_niveau_et_pari_absent():
    assert suivi.evaluer("QUINTE_PLUS", [12, 4, 6, 11, 8, 1, 2, 3], RAPS)["niveau"] == "Quinté+ Désordre"
    assert suivi.evaluer("TRIO", [4, 12, 6], RAPS) is None      # pas de rapports Trio : course non comptée


def test_statistiques_et_favoris(base):
    with db.session() as con:
        for i in range(3):
            cid = f"2026120{i + 1}_R1_C1"
            con.execute("INSERT INTO courses (course_id, jour, reunion, course, groupe, arrivee, arrivee_definitive, depart_ts)"
                        " VALUES (?,?,?,?,?,?,1,0)", (cid, f"2026-12-0{i + 1}", 1, 1, "TROT", json.dumps([4, 12, 6, 11, 8])))
            for r in parsing.parse_rapports_detail(DEFS, cid):
                con.execute("INSERT INTO rapports_detail VALUES (:course_id,:type_pari,:rang,:libelle,:combinaison,:dividende_1e)", r)
            sels = [{"titre": "🛡️ Simple gagnant (base)", "type": "SIMPLE_GAGNANT", "nums": [4 if i < 2 else 6]},
                    {"titre": "Trio (4 chevaux)", "type": "TRIO", "nums": [4, 12, 6, 11]}]
            con.execute("INSERT INTO selections_figees VALUES (?,?,?,?,?,?,?,?,?)",
                        (cid, 0, "direct", "v", "TROT", "🟢" if i else "🔴", 0, json.dumps(sels), json.dumps([12, 4, 6])))
    s = suivi.statistiques("direct")
    assert s["courses_evaluees"] == 3 and s["du"] == "2026-12-01"
    sg = s["selections"][0]
    assert [x["titre"] for x in s["selections"]] == ["🛡️ Simple gagnant (base)"]      # Trio sans rapports : ignoré
    assert sg["courses"] == 3 and sg["touches"] == 2 and sg["gain"] == 4.0 and sg["rendement"] == pytest.approx(4 / 3 - 1)
    assert sg["favoris"]["touches"] == 0                       # le favori (12) n'a pas gagné
    assert sg["par_voyant"]["🟢"]["courses"] == 2
    assert sg["courbe"][-1] == ["2026-12-03", 1.0]


def test_figer_une_seule_fois(base):
    partants = [{"num": n, "non_partant": False, "proba": p, "cote": c, "role": r}
                for n, p, c, r in ((1, 0.4, 2.0, "🛡️ Base solide"), (2, 0.3, 3.5, "🛡️ Base solide"),
                                   (3, 0.2, 6.0, "⚡ Challenger"), (4, 0.1, 9.0, "📋 Chance régulière"))]
    v = {"course": {"course_id": "20261205_R1_C1", "groupe": "TROT", "quinte": False, "difficulte": {"voyant": "🟢"},
                    "paris_proposes": ["SIMPLE_GAGNANT", "COUPLE_GAGNANT", "TRIO"]},
         "partants": partants, "modele": {"version": "test"}}
    assert suivi.figer(v) is True
    v["partants"][0]["proba"] = 0.01                          # même si la vue change ensuite…
    assert suivi.figer(v) is False                            # … la sélection figée n'est jamais réécrite
    with db.session() as con:
        r = con.execute("SELECT * FROM selections_figees").fetchone()
    sels = json.loads(r["selections"])
    assert r["source"] == "direct" and r["voyant"] == "🟢" and json.loads(r["favoris"]) == [1, 2, 3, 4]
    assert {s["type"] for s in sels} == {"SIMPLE_GAGNANT", "COUPLE_GAGNANT", "TRIO"}
    assert next(s for s in sels if s["type"] == "TRIO")["nums"] == [1, 2, 3, 4]
