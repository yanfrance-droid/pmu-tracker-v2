"""Collecteur autonome (tourne en continu, 24 h/24).

Toutes les minutes :
- programme du jour rafraîchi (toutes les 10 min) ;
- cotes photographiées à 30, 10 et 3 minutes du départ ; prédiction figée au dernier instantané ;
- arrivées et rapports officiels récupérés après la course, puis chargés en base.
Chaque nuit (03:00) : sauvegarde de la base, rattrapage des 7 derniers jours.
Chaque lundi (04:30) : réentraînement et validation du modèle.
Premier démarrage sur une base vide : l'historique (PMU_HISTORIQUE_JOURS, 365 par défaut) est téléchargé
en arrière-plan, sans bloquer la surveillance des courses du jour, puis le modèle est entraîné.
"""
from __future__ import annotations

import logging
import os
import shutil
import sqlite3
import threading
import time
import traceback
from datetime import date, datetime, timedelta

from . import api, backfill, db, ingest, model, service
from .config import BACKUP_DIR, DB_PATH, FREEZE_MINUTES, RAW_DIR, SNAPSHOT_MINUTES

log = logging.getLogger("collecteur")


def _meta_get(con, k):
    r = con.execute("SELECT valeur FROM meta WHERE cle=?", (k,)).fetchone()
    return r[0] if r else None


def _meta_set(con, k, v):
    con.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (k, str(v)))


def snapshot(cid: str, minutes: int) -> None:
    rows, _ = service.fetch_live(cid, force=True)
    t = service.now_ms()
    with db.session() as con:
        for r in rows:
            con.execute("INSERT OR IGNORE INTO cotes_snapshots VALUES (?,?,?,?,?,?,?)",
                        (cid, t, minutes, r["num"], r["cote_finale"], r["cote_finale_tabac"], r["statut"]))
    if minutes == FREEZE_MINUTES:
        service.freeze_prediction(cid, minutes)


def tick_courses(today: date) -> None:
    now = service.now_ms()
    with db.session() as con:
        courses = [dict(r) for r in con.execute(
            "SELECT course_id, depart_ts, arrivee_definitive FROM courses WHERE jour=?", (today.isoformat(),))]
        done = {(r[0], r[1]) for r in con.execute(
            "SELECT DISTINCT course_id, minutes_avant FROM cotes_snapshots WHERE course_id LIKE ?", (today.strftime("%Y%m%d") + "%",))}
    for c in courses:
        if not c["depart_ts"] or c["arrivee_definitive"]:
            continue
        mins = (c["depart_ts"] - now) / 60000
        for w in SNAPSHOT_MINUTES:
            if 0 < mins <= w and (c["course_id"], w) not in done:
                # une seule photo par fenêtre : la plus proche (ex. à 2 min on ne prend pas celle de 30)
                if w != min(x for x in SNAPSHOT_MINUTES if x >= mins):
                    continue
                try:
                    snapshot(c["course_id"], w)
                    log.info("Instantané %s à %d min", c["course_id"], w)
                except api.PMUError as e:
                    with db.session() as con:
                        db.log_sante(con, "ERREUR", "cotes", f"{c['course_id']} : {e}")


def tick_resultats(d: date) -> int:
    """Récupère participants + rapports des courses terminées non encore archivées."""
    prog = api.load_raw(RAW_DIR, d, "programme")
    n = 0
    dispo = {(r.get("numOfficiel"), c.get("numOrdre")): bool(c.get("rapportsDefinitifsDisponibles"))
             for r in prog["programme"].get("reunions", []) for c in r.get("courses", [])}
    for rn, cn in backfill.courses_terminees(prog):
        base = f"R{rn}C{cn}"
        if api.has_raw(RAW_DIR, d, base + "_def"):
            deja = api.load_raw(RAW_DIR, d, base + "_def")
            # rapports déjà là, ou définitivement absents (courses étrangères sans rapports) : rien à faire
            if deja is not None or not dispo.get((rn, cn)):
                continue
        for suffix in ("_part", "_egag", "_def"):
            p = api.raw_path(RAW_DIR, d, base + suffix)
            if os.path.exists(p):
                os.remove(p)           # versions d'avant course : on remplace par les données finales
        backfill.fetch_course(d, rn, cn)
        n += 1
    if n:
        with db.session() as con:
            ingest.ingest_day(con, d)
    return n


def backup() -> str:
    os.makedirs(BACKUP_DIR, exist_ok=True)
    dest = os.path.join(BACKUP_DIR, f"pmu_{datetime.now():%Y%m%d_%H%M}.db")
    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(dest)
    with dst:
        src.backup(dst)
    src.close()
    dst.close()
    olds = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("pmu_") and f.endswith(".db"))
    for f in olds[:-7]:
        os.remove(os.path.join(BACKUP_DIR, f))
    return dest


def nightly() -> None:
    backup()
    for i in range(1, 8):
        d = date.today() - timedelta(days=i)
        backfill.fetch_day(d, refresh_programme=not api.has_raw(RAW_DIR, d, "programme") or i <= 2)
        with db.session() as con:
            ingest.ingest_day(con, d)
    service.invalidate_state()


def retrain() -> None:
    with db.session() as con:
        rapport = model.train_and_validate(con, verbose=False)
    model.save(rapport)
    service.invalidate_state()
    statuts = {g: v.get("statut") for g, v in rapport["groupes"].items()}
    with db.session() as con:
        db.log_sante(con, "INFO", "modele", f"Réentraînement {rapport['version']} : {statuts}")


def amorcage(jours: int) -> None:
    """Télécharge l'historique manquant (du plus récent au plus ancien), puis entraîne le modèle."""
    try:
        for i in range(1, jours + 1):
            d = date.today() - timedelta(days=i)
            try:
                backfill.fetch_day(d, workers=4)
                with db.session() as con:
                    ingest.ingest_day(con, d)
                    _meta_set(con, "amorcage_progression", f"{i}/{jours}")
            except api.PMUError as e:
                log.warning("Amorçage %s : %s", d, e)
        retrain()
        with db.session() as con:
            _meta_set(con, "amorcage", "termine")
            db.log_sante(con, "INFO", "amorcage", f"Historique de {jours} jours chargé, modèle entraîné")
    except Exception as e:
        log.error("Amorçage interrompu : %s", traceback.format_exc())
        with db.session() as con:
            db.log_sante(con, "ERREUR", "amorcage", f"{type(e).__name__}: {e} (reprise au prochain démarrage)")


def lancer_amorcage_si_besoin() -> None:
    jours = int(os.environ.get("PMU_HISTORIQUE_JOURS", "365"))
    with db.session() as con:
        fait = _meta_get(con, "amorcage") == "termine"
        nb = con.execute("SELECT COUNT(*) FROM courses WHERE arrivee_definitive=1").fetchone()[0]
        if not fait and nb >= 2000:         # base déjà fournie (copie de data/) : rien à télécharger
            _meta_set(con, "amorcage", "termine")
            fait = True
    if not fait and jours > 0:
        log.info("Base vide ou incomplète : téléchargement de %d jours d'historique en arrière-plan", jours)
        threading.Thread(target=amorcage, args=(jours,), name="amorcage", daemon=True).start()


def run_forever() -> None:
    db.init()
    lancer_amorcage_si_besoin()
    last_prog = 0.0
    while True:
        t0 = time.time()
        today = date.today()
        try:
            if time.time() - last_prog > 600:
                service.ensure_programme(today, force=True)
                last_prog = time.time()
            tick_courses(today)
            if datetime.now().minute % 10 == 0:
                tick_resultats(today)
                if datetime.now().hour < 4 and api.has_raw(RAW_DIR, today - timedelta(days=1), "programme"):
                    tick_resultats(today - timedelta(days=1))      # courses tardives de la veille
            with db.session() as con:
                now = datetime.now()
                if now.hour == 3 and _meta_get(con, "nightly") != today.isoformat():
                    _meta_set(con, "nightly", today.isoformat())
                    con.commit()
                    nightly()
                    db.log_sante(con, "INFO", "nuit", "Sauvegarde et rattrapage effectués")
                if now.weekday() == 0 and now.hour == 4 and now.minute >= 30 and _meta_get(con, "retrain") != today.isoformat():
                    _meta_set(con, "retrain", today.isoformat())
                    con.commit()
                    retrain()
                if not os.path.exists(os.path.join(os.path.dirname(DB_PATH), "models", "modele_actif.json")) and _meta_get(con, "retrain") is None                         and _meta_get(con, "amorcage") == "termine":
                    _meta_set(con, "retrain", "initial")
                    con.commit()
                    retrain()
                _meta_set(con, "heartbeat", int(time.time()))
        except api.PMUError as e:
            log.warning("PMU : %s", e)
            with db.session() as con:
                db.log_sante(con, "ERREUR", "pmu", str(e))
        except Exception as e:  # le collecteur ne doit jamais mourir : on journalise et on continue
            log.error("Erreur inattendue : %s", traceback.format_exc())
            with db.session() as con:
                db.log_sante(con, "ERREUR", "collecteur", f"{type(e).__name__}: {e}")
        time.sleep(max(5.0, 60 - (time.time() - t0)))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    run_forever()
