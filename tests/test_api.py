from fastapi.testclient import TestClient

from web.server import app


def test_sante_et_healthz(base):
    c = TestClient(app)
    assert c.get("/healthz").json() == {"ok": True}
    s = c.get("/api/sante").json()
    assert s["base"]["courses_terminees"] == 0 and "collecteur" in s
    assert c.get("/api/modele").json()["statut"] == "absent"


def test_bilan_vide(base):
    b = TestClient(app).get("/api/bilan?jours=30").json()
    assert b["courses_evaluees"] == 0


def test_pwa_servie(base):
    c = TestClient(app)
    assert "PMU Tracker" in c.get("/").text
    r = c.get("/sw.js")
    assert r.status_code == 200 and "javascript" in r.headers["content-type"]
    assert c.get("/static/manifest.webmanifest").status_code == 200
