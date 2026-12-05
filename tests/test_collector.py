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
