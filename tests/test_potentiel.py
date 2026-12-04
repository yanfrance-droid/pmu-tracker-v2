"""La pastille 🟢/🟠/🔴 doit donner exactement le même résultat que l'appli d'origine."""
from pmutracker.potentiel import evaluer


def test_quinte_gros_peloton_haut_potentiel():
    c = {"quinte": 1, "nb_partants": 16, "allocation": 56000, "paris": ["X"] * 20, "discipline": "ATTELE"}
    r = evaluer(c)
    assert r["score"] == 25 + 25 + 20 + 15 + 15 == 100 and r["voyant"] == "🟢"
    assert r["motifs"].startswith("Événement Quinté+")


def test_seuils_identiques_a_l_origine():
    # 8 partants (8) + 20 000 € (8) + 13 paris (10) + attelé (15) = 41 -> intermédiaire
    c = {"quinte": 0, "nb_partants": 8, "allocation": 20000, "paris": ["X"] * 13, "discipline": "ATTELE"}
    assert evaluer(c)["score"] == 41 and evaluer(c)["voyant"] == "🟠"
    # petit lot d'obstacle : 0 + 2 + 3 + 6 = 11 -> faible
    c = {"quinte": 0, "nb_partants": 6, "allocation": 9000, "paris": ["X"] * 5, "discipline": "HAIE"}
    assert evaluer(c)["score"] == 11 and evaluer(c)["voyant"] == "🔴"
    # Pick 5 (paris en JSON, comme en base)
    c = {"quinte": 0, "nb_partants": 14, "allocation": 30000, "paris": '["E_SUPER_PICK5", "SIMPLE_GAGNANT"]', "discipline": "PLAT"}
    assert evaluer(c)["score"] == 15 + 25 + 14 + 3 + 15 == 72


def test_quinte_detecte_par_evenement():
    from datetime import date
    from pmutracker.parsing import parse_course
    c = {"numOrdre": 1, "paris": [], "evenement": True}
    assert parse_course(c, {"numOfficiel": 1}, date(2026, 12, 5))["quinte"] == 1
