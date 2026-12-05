"""Appli utilisable sur un petit serveur : mémoire bornée, pages jamais bloquées par le PMU,
et aucun faux classement quand les cotes ne sont pas encore publiées."""
import time
import urllib.error
from datetime import date, timedelta

import pytest

from pmutracker import api, db, features, model, service


def _course(cid, jour, definitive=1, depart_ts=None):
    with db.session() as con:
        con.execute("INSERT INTO courses(course_id, jour, reunion, course, depart_ts, groupe, distance, hippodrome_code, "
                    "arrivee, arrivee_definitive, libelle, hippodrome, discipline) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (cid, jour, 1, int(cid[-1]), depart_ts, "TROT", 2100, "VIN", "[]", definitive, "PRIX", "VINCENNES",
                     "ATTELE"))


def _partants(cid, gagnant, cotes=None):
    with db.session() as con:
        for n in (1, 2, 3, 4):
            con.execute("INSERT INTO partants(course_id, num, nom, cheval_id, jockey_key, entraineur_key, statut, "
                        "position, musique, cote_finale) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (cid, n, f"CHEVAL {n}", f"H{n}", f"J{n}", f"E{n % 2}", "PARTANT",
                         1 if n == gagnant else n + 1, "1a2a3a", (cotes or {}).get(n)))


@pytest.fixture()
def cache_vide():
    service.invalidate_state()
    yield
    service.invalidate_state()


def test_sans_cotes_pas_de_probabilites_egales():
    out = model.predict(None, "TROT", {1: {}, 2: {}, 3: {}}, {})
    assert all(v["p_marche"] is None and v["p_modele"] is None for v in out.values())


def test_course_sans_cotes_ni_classement_ni_selection(base, cache_vide, monkeypatch):
    demain = date.today() + timedelta(days=2)
    cid = demain.strftime("%Y%m%d") + "_R1_C1"
    _course(cid, demain.isoformat(), definitive=0, depart_ts=int(time.time() * 1000) + 86_400_000)
    _partants(cid, gagnant=None)
    monkeypatch.setattr(service, "fetch_live", lambda c, force=False: (service.get_partants_db(c), time.time()))
    v = service.course_view(cid)
    assert v["sans_cotes"] is True
    assert all(p["proba"] is None and p["p_place"] is None for p in v["partants"])
    assert service.selections_view(cid)["selections"] == []


def test_course_avec_cotes_classement_normal(base, cache_vide, monkeypatch):
    j = date.today()
    cid = j.strftime("%Y%m%d") + "_R1_C1"
    _course(cid, j.isoformat(), definitive=0, depart_ts=int(time.time() * 1000) + 3_600_000)
    _partants(cid, gagnant=None, cotes={1: 8.0, 2: 2.0, 3: 5.0, 4: 12.0})
    monkeypatch.setattr(service, "fetch_live", lambda c, force=False: (service.get_partants_db(c), time.time()))
    v = service.course_view(cid)
    assert v["sans_cotes"] is False
    assert [p["num"] for p in v["partants"]] == [2, 3, 1, 4]


def test_cache_statistiques_borne_et_jours_a_venir_partages(base, cache_vide, monkeypatch):
    calculs = []
    monkeypatch.setattr(service, "build_state", lambda con, d: calculs.append(d) or features.FeatureBuilder())
    t = date.today()
    for d in (t, t + timedelta(days=1), t + timedelta(days=2), t + timedelta(days=5)):
        service.state_for(d)
    assert calculs == [t, t + timedelta(days=1)]          # les jours à venir partagent les statistiques de demain
    for k in range(1, 6):
        service.state_for(t - timedelta(days=k))
        assert len(service._state_cache) <= service.STATE_MAX
    assert len(calculs) == 7


def test_build_state_identique_a_une_lecture_globale(base):
    jours = ["2026-06-01", "2026-06-01", "2026-06-02", "2026-06-03"]
    for i, j in enumerate(jours):
        cid = j.replace("-", "") + f"_R1_C{i + 1}"
        _course(cid, j)
        _partants(cid, gagnant=1 + i % 4)
    with db.session() as con:
        fb = features.build_state(con, date(2026, 6, 4))
        ref = features.FeatureBuilder()
        for c, ps in features.load_history(con):
            ref.add_result(c, ps)
        ref.flush_before(date(2026, 6, 4))
        c = dict(con.execute("SELECT * FROM courses LIMIT 1").fetchone(), jour="2026-06-04")
        ps = [dict(r) for r in con.execute("SELECT * FROM partants WHERE course_id=?", (c["course_id"],))]
    assert fb.features(c, ps, {1: 2.0, 2: 3.0, 3: 5.0, 4: 9.0}) == ref.features(c, ps, {1: 2.0, 2: 3.0, 3: 5.0, 4: 9.0})
    assert len(fb.s.chevaux["H1"]) == 4


def test_appel_pmu_rapide_sans_attente_inutile(monkeypatch):
    attentes, essais = [], []

    def echec(req, timeout):
        essais.append(timeout)
        raise urllib.error.URLError("hors ligne")

    monkeypatch.setattr(api.urllib.request, "urlopen", echec)
    monkeypatch.setattr(api.time, "sleep", attentes.append)
    monkeypatch.setattr(api._limiter, "wait", lambda: None)
    monkeypatch.setattr(service, "APPELS_RAPIDES", True)
    with pytest.raises(api.PMUError):
        api.get_json("http://exemple.invalid/x", **service._pmu_kw())
    assert essais == [6.0, 6.0] and attentes == [1.5]      # 2 essais courts, pas d'attente après le dernier
