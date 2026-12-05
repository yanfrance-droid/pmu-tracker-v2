import gzip
import os
import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from pmutracker import api, collector, db, restauration
from pmutracker.config import BACKUP_DIR, RAW_DIR


def _course(con, cid, jour):
    con.execute("INSERT INTO courses(course_id, jour, reunion, course, arrivee_definitive) VALUES (?,?,1,1,1)", (cid, jour))


def _prono(con, cid, ts):
    con.execute("INSERT INTO predictions(course_id, fige_a, modele_version, probas) VALUES (?,?, 'v', '{}')", (cid, ts))


def _compte(table, chemin=None):
    con = sqlite3.connect(chemin or db.DB_PATH)
    try:
        return con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        con.close()


@pytest.fixture()
def propre(base):
    restauration._nettoyer_travail()
    for n in os.listdir(BACKUP_DIR):
        if n.startswith("avant_restauration_"):
            os.remove(os.path.join(BACKUP_DIR, n))
    return base


def test_cycle_complet_reprend_les_pronostics_recents(propre):
    with db.session() as con:
        _course(con, "20261201_R1_C1", "2026-12-01")
        _course(con, "20261202_R1_C1", "2026-12-02")
        _prono(con, "20261201_R1_C1", 1)
    gz, dossier = collector.copie_a_telecharger()
    with db.session() as con:                                   # la vie continue après la copie
        _course(con, "20261203_R1_C1", "2026-12-03")
        _prono(con, "20261203_R1_C1", 2)
    infos = restauration.preparer_fichier("pmu_sauvegarde_20261202_1200.db.gz", gz)
    assert infos["courses"] == 2 and infos["au"] == "2026-12-02" and infos["actuelle"]["courses"] == 3
    assert _compte("courses") == 3                              # rien n'est touché avant confirmation
    bilan = restauration.appliquer(infos["jeton"])
    assert _compte("courses") == 2                              # la copie est en place
    assert _compte("predictions") == 2                          # le pronostic figé récent est conservé
    assert bilan["repris"]["predictions"] == 1
    assert bilan["copie_securite"].endswith(".db.gz")           # copie de sécurité compressée
    securite = os.path.join(os.path.dirname(dossier), "securite.db")
    with gzip.open(os.path.join(BACKUP_DIR, bilan["copie_securite"]), "rb") as fi, open(securite, "wb") as fo:
        fo.write(fi.read())
    assert _compte("courses", securite) == 3                    # on peut revenir en arrière
    os.remove(securite)
    with db.session() as con:
        assert con.execute("SELECT valeur FROM meta WHERE cle='restauration'").fetchone()[0] == "a_rattraper"
    assert restauration.candidat() is None
    assert any(c["securite"] for c in restauration.copies_serveur())
    import shutil
    shutil.rmtree(dossier, ignore_errors=True)


@pytest.mark.parametrize("contenu, message", [
    (b"pas une base du tout" * 10, "n'est pas une sauvegarde"),
    (gzip.compress(b"SQLite format 3\x00" + b"x" * 5000)[:-20], "abîmé"),
])
def test_fichiers_refuses(propre, tmp_path, contenu, message):
    f = tmp_path / "f.gz"
    f.write_bytes(contenu)
    with pytest.raises(restauration.RestaurationError, match=message):
        restauration.preparer_fichier("f.gz", str(f))
    assert restauration.candidat() is None


def test_base_etrangere_ou_piegee_refusee(propre, tmp_path):
    autre = tmp_path / "autre.db"
    con = sqlite3.connect(autre)
    con.execute("CREATE TABLE clients(id)")
    con.commit()
    con.close()
    with pytest.raises(restauration.RestaurationError, match="pas une base PMU Tracker"):
        restauration.preparer_fichier("autre.db", str(autre))
    piege = tmp_path / "piege.db"
    db.init(str(piege))
    con = sqlite3.connect(piege)
    _course(con, "c", "2026-12-01")
    con.execute("CREATE TRIGGER t AFTER INSERT ON predictions BEGIN DELETE FROM courses; END")
    con.commit()
    con.close()
    with pytest.raises(restauration.RestaurationError, match="éléments inconnus"):
        restauration.preparer_fichier("piege.db", str(piege))


def test_copie_vide_refusee(propre, tmp_path):
    vide = tmp_path / "vide.db"
    db.init(str(vide))
    with pytest.raises(restauration.RestaurationError, match="aucune course"):
        restauration.preparer_fichier("vide.db", str(vide))


def test_jeton_et_chemins_controles(propre):
    with pytest.raises(restauration.RestaurationError, match="n'est plus prête"):
        restauration.appliquer("faux")
    with pytest.raises(restauration.RestaurationError, match="introuvable"):
        restauration.preparer_serveur("volume:../pmu.db")


def test_copie_de_la_nuit_proposee(propre):
    with db.session() as con:
        _course(con, "20261201_R1_C1", "2026-12-01")
    collector.backup()
    copies = [c for c in restauration.copies_serveur() if not c["securite"]]
    assert copies and copies[0]["id"].startswith("volume:pmu_")
    assert restauration.preparer_serveur(copies[0]["id"])["courses"] == 1
    restauration.abandonner()


def test_api_envoi_puis_restauration(propre):
    with db.session() as con:
        _course(con, "20261201_R1_C1", "2026-12-01")
    c = TestClient(app_())
    fichier = c.get("/api/sauvegarde/telecharger").content
    with db.session() as con:
        _course(con, "20261202_R1_C1", "2026-12-02")
    r = c.put("/api/restauration/fichier", content=fichier, headers={"X-Nom-Fichier": "pmu_sauvegarde_20261201_1200.db.gz"})
    assert r.status_code == 200, r.text
    assert c.get("/api/restauration").json()["candidat"]["courses"] == 1
    assert c.post("/api/restauration/appliquer", json={"jeton": "faux"}).status_code == 400
    assert c.post("/api/restauration/appliquer", json={"jeton": r.json()["jeton"]}).status_code == 200
    assert _compte("courses") == 1
    s = c.get("/api/sante").json()
    assert s["restauration"]["etat"] == "a_rattraper" and s["restauration"]["bilan"]["courses"] == 1
    assert c.put("/api/restauration/fichier", content=b"nimporte quoi").status_code == 400


def app_():
    from web.server import app
    return app


def test_jours_a_recharger_depuis_l_archive(propre):
    hier = date.today() - timedelta(days=1)
    api.save_raw(RAW_DIR, hier, "programme", {"programme": {"reunions": []}})
    assert hier in collector.jours_a_recharger(3)
    assert hier not in collector.jours_manquants(3)


def test_resume_des_sauvegardes(propre):
    for n in os.listdir(BACKUP_DIR):
        os.remove(os.path.join(BACKUP_DIR, n))
    from web.server import app
    c = TestClient(app)
    r = c.get("/api/sauvegarde/etat").json()
    assert r["derniere"] is None and not r["a_jour"] and r["volume"]["copies"] == 0
    with db.session() as con:
        _course(con, "20261201_R1_C1", "2026-12-01")
    collector.backup()
    r = c.get("/api/sauvegarde/etat").json()
    assert r["a_jour"] and r["volume"]["copies"] == 1 and r["volume"]["garder"] == 7
    assert "mot_de_passe" not in r["nextcloud"]
