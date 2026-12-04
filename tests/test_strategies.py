"""Rôles, difficulté et sélections : mêmes règles que l'appli d'origine."""
from pmutracker import strategies as s

TOUS = ["SIMPLE_GAGNANT", "SIMPLE_PLACE", "COUPLE_GAGNANT", "COUPLE_PLACE", "DEUX_SUR_QUATRE", "TRIO", "TIERCE",
        "QUARTE_PLUS", "QUINTE_PLUS", "MULTI"]


def _course(probas, cotes):
    return [{"num": i + 1, "proba": p, "cote": c, "p_place": min(1, 2.5 * p)} for i, (p, c) in enumerate(zip(probas, cotes))]


def test_roles():
    assert s.role({"proba": 0.30, "cote": 2.5}) == "🛡️ Base solide"
    assert s.role({"proba": 0.15, "cote": 5}) == "⚡ Challenger"
    assert s.role({"proba": 0.08, "cote": 12, "evolution_pct": -20}) == "💣 Outsider spéculatif"
    assert s.role({"proba": 0.08, "cote": 6}) == "📋 Chance régulière"
    assert s.role({"proba": 0.02, "cote": 40, "ferrure": "D4"}) == "🎲 Coup de poker"
    assert s.role({"proba": 0.02, "cote": 40}) == "📉 Second choix"


def test_difficulte_regle_origine():
    lisible = _course([0.35, 0.28, 0.1, 0.1, 0.09, 0.08], [2.2, 3.0, 9, 10, 11, 12])
    for r in lisible:
        r["role"] = s.role(r)
    assert s.difficulte(lisible)["voyant"] == "🟢"
    ouverte = _course([0.11] * 9, [8.0] * 9)
    for r in ouverte:
        r["role"] = s.role(r)
    assert s.difficulte(ouverte)["voyant"] == "🔴"


def test_selections_tailles_et_paris_proposes():
    cl = _course([0.2, 0.15, 0.12, 0.1, 0.09, 0.08, 0.07, 0.06, 0.05, 0.04, 0.04], [4, 5, 6, 8, 9, 10, 12, 14, 16, 20, 22])
    sel = {x["titre"]: x for x in s.selections(cl, TOUS, quinte=True)}
    q = sel["🏆 Quinté+ (8 chevaux hiérarchisés)"]
    assert q["nums"] == [1, 2, 3, 4, 5, 6, 7, 8] and q["champ_reduit"]["bases"] == [1, 2]
    assert q["champ_reduit"]["combinaisons_champ_reduit"] == 10          # C(5,3), comme l'origine
    assert len(sel["Tiercé (5 chevaux)"]["nums"]) == 5 and len(sel["Quarté+ (6 chevaux)"]["nums"]) == 6
    assert len(sel["Trio (4 chevaux)"]["nums"]) == 4 and len(sel["2 sur 4 (3 chevaux)"]["nums"]) == 3
    assert "Super 4 (ordre)" not in sel                                  # pas proposé sur cette course
    sans_quinte = {x["titre"] for x in s.selections(cl, ["SIMPLE_GAGNANT", "COUPLE_GAGNANT"], quinte=False)}
    assert "🎯 Sélection prioritaire (8 partants)" in sans_quinte and "Tiercé (5 chevaux)" not in sans_quinte
