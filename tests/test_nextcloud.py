"""Sauvegarde Nextcloud testée contre un faux serveur WebDAV local."""
import base64
import gzip
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from pmutracker import db, nextcloud


class FauxNextcloud(BaseHTTPRequestHandler):
    fichiers: dict = {}
    dossiers: set = set()
    auth = "Basic " + base64.b64encode(b"yann:app-pass").decode()

    def log_message(self, *a):
        pass

    def _ok_auth(self):
        if self.headers.get("Authorization") != self.auth:
            self.send_response(401); self.end_headers(); return False
        return True

    def do_MKCOL(self):
        if not self._ok_auth(): return
        code = 405 if self.path in self.dossiers else 201
        self.dossiers.add(self.path); self.send_response(code); self.end_headers()

    def do_PUT(self):
        if not self._ok_auth(): return
        n = int(self.headers.get("Content-Length", 0))
        self.fichiers[self.path] = self.rfile.read(n); self.send_response(201); self.end_headers()

    def do_DELETE(self):
        if not self._ok_auth(): return
        self.fichiers.pop(self.path, None); self.send_response(204); self.end_headers()

    def do_PROPFIND(self):
        if not self._ok_auth(): return
        base = self.path.rstrip("/")
        hrefs = "".join(f"<d:response><d:href>{p}</d:href></d:response>" for p in self.fichiers if p.startswith(base + "/"))
        body = f'<?xml version="1.0"?><d:multistatus xmlns:d="DAV:"><d:response><d:href>{base}/</d:href></d:response>{hrefs}</d:multistatus>'.encode()
        self.send_response(207); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)


@pytest.fixture()
def serveur():
    FauxNextcloud.fichiers, FauxNextcloud.dossiers = {}, set()
    srv = HTTPServer(("127.0.0.1", 0), FauxNextcloud)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_mot_de_passe_jamais_expose_et_efface_si_adresse_change(base, serveur):
    r = nextcloud.mettre_a_jour({"actif": True, "url": serveur, "utilisateur": "yann", "mot_de_passe": "app-pass"})
    assert "mot_de_passe" not in r and r["mot_de_passe_enregistre"]
    r = nextcloud.mettre_a_jour({"url": "https://autre-serveur.example"})
    assert not r["mot_de_passe_enregistre"]          # le mot de passe ne suit pas vers une autre adresse


def test_tester_et_envoyer_avec_rotation(base, serveur, tmp_path, monkeypatch):
    nextcloud.mettre_a_jour({"actif": True, "url": serveur, "utilisateur": "yann", "mot_de_passe": "app-pass", "garder": 2})
    assert "réussie" in nextcloud.tester()
    src = tmp_path / "pmu.db"
    src.write_bytes(b"SQLite format 3\x00" + b"x" * 1000)
    # 3 envois avec des noms distincts -> seules les 2 plus récentes restent
    import time as vrai_time
    for i in range(3):
        monkeypatch.setattr(vrai_time, "strftime", lambda fmt, *a, i=i: f"2026120{i}_0300")
        nextcloud.envoyer(str(src))
    monkeypatch.undo()
    restants = sorted(p for p in FauxNextcloud.fichiers if p.endswith(".db.gz"))
    assert [p.rsplit("/", 1)[-1] for p in restants] == ["pmu_20261201_0300.db.gz", "pmu_20261202_0300.db.gz"]
    assert gzip.decompress(FauxNextcloud.fichiers[restants[-1]]) == src.read_bytes()
    assert all("/remote.php/dav/files/yann/PMU-Tracker/" in p for p in restants)


def test_identifiants_refuses(base, serveur):
    nextcloud.mettre_a_jour({"actif": True, "url": serveur, "utilisateur": "yann", "mot_de_passe": "faux"})
    with pytest.raises(nextcloud.NextcloudError, match="Identifiants refusés.*mot de passe d'application"):
        nextcloud.tester()


def test_desactive_ne_fait_rien(base, tmp_path):
    nextcloud.mettre_a_jour({"actif": False})
    assert nextcloud.sauvegarde_quotidienne(str(tmp_path / "x.db")) is None


def test_api_reglages(base):
    from fastapi.testclient import TestClient
    from web.server import app
    c = TestClient(app)
    r = c.post("/api/reglages/nextcloud", json={"actif": False, "url": "cloud.exemple.fr", "utilisateur": "u", "mot_de_passe": "p"}).json()
    assert r["url"] == "https://cloud.exemple.fr" and "mot_de_passe" not in r
    assert "mot_de_passe" not in c.get("/api/reglages/nextcloud").json()


@pytest.mark.parametrize("saisi, base, user", [
    ("cloud.exemple.fr", "https://cloud.exemple.fr", ""),
    ("https://cloud.exemple.fr/", "https://cloud.exemple.fr", ""),
    ("https://cloud.exemple.fr/index.php/apps/files/?dir=/", "https://cloud.exemple.fr", ""),
    ("https://cloud.exemple.fr/remote.php/dav/files/jean%20dupont/", "https://cloud.exemple.fr", "jean dupont"),
    ("https://maison.fr/nextcloud/index.php/login", "https://maison.fr/nextcloud", ""),
    ("http://192.168.0.20:8080/remote.php/webdav", "http://192.168.0.20:8080", ""),
])
def test_adresse_copiee_du_navigateur(saisi, base, user):
    assert nextcloud.normalise_adresse(saisi) == (base, user)


def test_identifiant_repris_de_l_adresse_webdav(base):
    r = nextcloud.mettre_a_jour({"url": "https://c.fr/remote.php/dav/files/yan/", "utilisateur": ""})
    assert r["url"] == "https://c.fr" and r["utilisateur"] == "yan"


@pytest.mark.parametrize("colle, adresse, dossier", [
    ("http://192.168.0.59:8080/apps/files/files/54804?dir=/Sauvegarde%20BD/Pmu%20Tracker/Auto",
     "http://192.168.0.59:8080", "Sauvegarde BD/Pmu Tracker/Auto"),
    ("192.168.0.59:8080/index.php/apps/files/?dir=/Sauvegardes", "http://192.168.0.59:8080", "Sauvegardes"),
    ("https://c.fr/remote.php/dav/files/yan/Sauvegarde%20BD/Auto/", "https://c.fr", "Sauvegarde BD/Auto"),
])
def test_lien_du_dossier_colle_dans_adresse(base, colle, adresse, dossier):
    """Comme dans d'autres applis : on colle le lien du dossier ouvert dans Nextcloud, l'appli fait le tri."""
    r = nextcloud.mettre_a_jour({"url": colle, "utilisateur": "yan", "dossier": "PMU-Tracker"})
    assert r["url"] == adresse and r["dossier"] == dossier


@pytest.mark.parametrize("faux", ["Sauvegarde BD/Pmu Tracker/Auto", "/Sauvegarde BD/Pmu Tracker/Auto", "https://"])
def test_dossier_mis_dans_adresse_refuse_clairement(base, faux):
    from fastapi.testclient import TestClient
    from web.server import app
    c = TestClient(app)
    resp = c.post("/api/reglages/nextcloud", json={"url": faux, "utilisateur": "u", "mot_de_passe": "p"})
    assert resp.status_code == 400 and "case « Dossier »" in resp.json()["detail"]
    assert c.post("/api/reglages/nextcloud/tester").json()["ok"] is False     # jamais d'« Internal Server Error »


def test_dossier_avec_pourcent_20_decode(base):
    assert nextcloud.mettre_a_jour({"dossier": "/Sauvegarde%20BD/Auto/"})["dossier"] == "Sauvegarde BD/Auto"


def test_jours_et_heure_par_defaut_et_enregistres(base):
    r = nextcloud.public()
    assert r["jours"] == [0, 1, 2, 3, 4, 5, 6] and r["heure"] == "03:00"
    r = nextcloud.mettre_a_jour({"url": "cloud.exemple.fr", "jours": [6, 2, 2], "heure": "7:05"})
    assert r["jours"] == [2, 6] and r["heure"] == "07:05"


@pytest.mark.parametrize("changes", [{"jours": []}, {"jours": [7]}, {"heure": "25:00"}, {"heure": "midi"}])
def test_jours_ou_heure_invalides_refuses(base, changes):
    from fastapi.testclient import TestClient
    from web.server import app
    rep = TestClient(app).post("/api/reglages/nextcloud", json={"url": "cloud.exemple.fr", **changes})
    assert rep.status_code == 400 and "Réglage invalide" in rep.json()["detail"]


def test_a_envoyer_selon_jour_heure_et_deja_fait():
    from datetime import datetime
    r = {"actif": True, "jours": [0, 3], "heure": "14:30"}     # lundi et jeudi
    lundi = datetime(2026, 12, 7, 14, 30)
    assert nextcloud.a_envoyer(lundi, None, r)
    assert nextcloud.a_envoyer(datetime(2026, 12, 7, 22, 0), "2026-12-04", r)     # serveur revenu plus tard
    assert not nextcloud.a_envoyer(datetime(2026, 12, 7, 14, 29), None, r)        # trop tôt
    assert not nextcloud.a_envoyer(lundi, "2026-12-07", r)                         # déjà fait aujourd'hui
    assert not nextcloud.a_envoyer(datetime(2026, 12, 8, 15, 0), None, r)          # mardi non coché
    assert not nextcloud.a_envoyer(lundi, None, r | {"actif": False})


def test_envoi_programme_copie_fraiche_puis_effacee(base, monkeypatch):
    import os
    from pmutracker import collector
    vus = []
    monkeypatch.setattr(nextcloud, "sauvegarde_quotidienne", lambda gz: vus.append((gz, os.path.exists(gz))) or "pmu_x.db.gz")
    assert collector.envoi_nextcloud_programme()
    assert vus and vus[0][1] and not os.path.exists(vus[0][0])
    with db.session() as con:
        assert con.execute("SELECT 1 FROM sante WHERE message='Sauvegarde envoyée sur Nextcloud'").fetchone()


def test_prochain_envoi():
    from datetime import datetime
    r = {"actif": True, "jours": [0, 3], "heure": "04:00"}           # lundi et jeudi
    assert nextcloud.prochain_envoi(datetime(2026, 12, 7, 3, 0), None, r) == "2026-12-07 04:00"        # lundi, avant l'heure
    assert nextcloud.prochain_envoi(datetime(2026, 12, 7, 5, 0), "2026-12-07", r) == "2026-12-10 04:00"  # fait → jeudi
    assert nextcloud.prochain_envoi(datetime(2026, 12, 7, 5, 0), None, r) == "2026-12-07 05:00"        # dû : maintenant
    assert nextcloud.prochain_envoi(datetime(2026, 12, 7, 5, 0), None, r | {"actif": False}) is None
    assert nextcloud.prochain_envoi(datetime(2026, 12, 10, 4, 30), "2026-12-10", r) == "2026-12-14 04:00"


def test_sauvegarder_maintenant_ne_touche_pas_aux_copies_de_la_nuit(base, monkeypatch):
    import os
    from fastapi.testclient import TestClient
    from pmutracker.config import BACKUP_DIR
    from web.server import app
    avant = sorted(os.listdir(BACKUP_DIR)) if os.path.isdir(BACKUP_DIR) else []
    envoyes = []
    monkeypatch.setattr(nextcloud, "envoyer", lambda gz, r=None: envoyes.append(os.path.exists(gz)) or "pmu_x.db.gz")
    rep = TestClient(app).post("/api/reglages/nextcloud/maintenant").json()
    assert rep["ok"] and envoyes == [True]
    assert (sorted(os.listdir(BACKUP_DIR)) if os.path.isdir(BACKUP_DIR) else []) == avant
    assert nextcloud.lire()["dernier_resultat"] == "OK : pmu_x.db.gz"


def test_etat_sauvegardes_donne_le_prochain_envoi(base):
    from fastapi.testclient import TestClient
    from web.server import app
    nextcloud.mettre_a_jour({"actif": True, "url": "cloud.exemple.fr", "garder": 7, "heure": "04:00"})
    nc = TestClient(app).get("/api/sauvegarde/etat").json()["nextcloud"]
    assert nc["garder"] == 7 and nc["prochain"] is not None
    nextcloud.mettre_a_jour({"actif": False})
    assert TestClient(app).get("/api/sauvegarde/etat").json()["nextcloud"]["prochain"] is None
