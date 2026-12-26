from datetime import date, timedelta

from pmutracker import api, collector
from pmutracker.config import RAW_DIR


def test_jours_manquants_ignore_ce_qui_est_archive(base):
    hier = date.today() - timedelta(days=1)
    api.save_raw(RAW_DIR, hier, "programme", {"programme": {"reunions": []}})
    manquants = collector.jours_manquants(3)
    assert hier not in manquants
    assert manquants == [date.today() - timedelta(days=2), date.today() - timedelta(days=3)]


def test_sauvegarde_externe(base, tmp_path, monkeypatch):
    import gzip
    import os
    import sqlite3
    ext = tmp_path / "nas"
    monkeypatch.setenv("PMU_SAUVEGARDE_EXTERNE", str(ext))
    collector.backup()
    fichiers = [f for f in os.listdir(ext) if f.endswith(".db.gz")]
    assert len(fichiers) == 1
    brut = tmp_path / "restaure.db"
    brut.write_bytes(gzip.decompress((ext / fichiers[0]).read_bytes()))
    con = sqlite3.connect(brut)
    assert con.execute("SELECT COUNT(*) FROM courses").fetchone()[0] == 0     # base lisible et intègre
    con.close()


def test_sauvegarde_a_telecharger(base, tmp_path):
    import gzip
    import os
    import sqlite3

    from fastapi.testclient import TestClient

    from web.server import app
    r = TestClient(app).get("/api/sauvegarde/telecharger")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/gzip"
    assert "attachment" in r.headers["content-disposition"] and "pmu_sauvegarde_" in r.headers["content-disposition"]
    brut = tmp_path / "restaure.db"
    brut.write_bytes(gzip.decompress(r.content))
    con = sqlite3.connect(brut)
    assert con.execute("SELECT COUNT(*) FROM courses").fetchone()[0] == 0      # base lisible et intègre
    con.close()
    racine = os.path.dirname(base)                                            # dossier temporaire effacé
    assert not [d for d in os.listdir(racine) if d.startswith("telechargement_")]


def test_copies_du_volume_compressees(base):
    import gzip
    import os
    import sqlite3
    from pmutracker.config import BACKUP_DIR
    for n in os.listdir(BACKUP_DIR):
        os.remove(os.path.join(BACKUP_DIR, n))
    ancienne = os.path.join(BACKUP_DIR, "pmu_20261201_0300.db")       # copie d'une ancienne version
    sqlite3.connect(ancienne).close()
    collector.backup()
    assert collector.compresser_anciennes_copies() == 1
    noms = sorted(os.listdir(BACKUP_DIR))
    assert all(n.endswith(".db.gz") for n in noms) and len(noms) == 2   # aucun fichier intermédiaire laissé
    for n in noms:
        with gzip.open(os.path.join(BACKUP_DIR, n), "rb") as f:
            assert f.read(16).startswith(b"SQLite format 3")


def test_resultats_sans_programme_du_jour_pas_d_erreur(base):
    """Juste après minuit, le programme du jour n'est pas encore téléchargé : rien à faire, pas d'erreur au journal."""
    jour = date(2031, 1, 1)
    assert not api.has_raw(RAW_DIR, jour, "programme")
    assert collector.tick_resultats(jour) == 0


def test_modele_sans_correction_des_places_a_recalculer(monkeypatch):
    from pmutracker import collector
    for m, attendu in ((None, False), ({"version": "ancien"}, True), ({"places": {}}, False)):
        monkeypatch.setattr(collector.model, "load", lambda m=m: m)
        assert collector.modele_incomplet() is attendu
