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
