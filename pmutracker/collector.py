"""Collecteur autonome (tourne en continu, 24 h/24).

Toutes les minutes :
- programme du jour rafraîchi (toutes les 10 min) ;
- cotes photographiées à 30, 10 et 3 minutes du départ ; prédiction figée au dernier instantané ;
- arrivées et rapports officiels récupérés après la course, puis chargés en base.
Chaque nuit (03:00) : sauvegarde de la base, rattrapage des 7 derniers jours.
Nextcloud (si activé) : aux jours et à l'heure choisis dans l'onglet 💾 Sauvegarde (par défaut chaque jour à 03:00).
Chaque lundi (04:30) : réentraînement et validation du modèle.
Au démarrage : les jours manquants de l'historique (PMU_HISTORIQUE_JOURS, 365 par défaut) sont téléchargés
en arrière-plan, sans bloquer la surveillance des courses du jour, puis le modèle est réentraîné.
Rien de ce qui est déjà archivé n'est retéléchargé.
"""
from __future__ import annotations

import logging
import os
import shutil
import sqlite3
import tempfile
import threading
import time
import traceback
from datetime import date, datetime, timedelta
from typing import Optional

from . import api, backfill, db, ingest, model, nextcloud, service, suivi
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
    """Récupère participants + rapports des courses terminées non encore archivées.
    Programme du jour pas encore téléchargé (juste après minuit) : rien à faire, le passage suivant s'en chargera."""
    if not api.has_raw(RAW_DIR, d, "programme"):
        return 0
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


def _rotation(dossier: str, prefixe: str, garder: int) -> None:
    olds = sorted(f for f in os.listdir(dossier) if f.startswith(prefixe))
    for f in olds[:-garder]:
        os.remove(os.path.join(dossier, f))


def compresser_anciennes_copies(dossier: str = BACKUP_DIR) -> int:
    """Copies non compressées laissées par les versions ≤ 2.0.14 (`pmu_*.db`, `avant_restauration_*.db`) :
    compressées une fois pour toutes (≈ 3 fois plus petites), l'original n'est effacé qu'après contrôle."""
    n = 0
    for nom in sorted(os.listdir(dossier)):
        if (nom.startswith("pmu_") or nom.startswith("avant_restauration_")) and nom.endswith(".db"):
            chemin = os.path.join(dossier, nom)
            try:
                db.sauvegarde_gz(chemin + ".gz", source=chemin)
                os.remove(chemin)
                n += 1
            except (OSError, sqlite3.DatabaseError) as e:
                log.warning("Compression de %s impossible : %s", nom, e)
    return n


def backup() -> str:
    """Copie cohérente et compressée de la base dans data/backups (7 copies, `pmu_AAAAMMJJ_HHMM.db.gz`).
    Si PMU_SAUVEGARDE_EXTERNE est défini (dossier monté vers un NAS, un disque USB…), la même copie y est
    aussi déposée, avec les modèles, et PMU_SAUVEGARDE_JOURS copies sont gardées (7 par défaut)."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = f"{datetime.now():%Y%m%d_%H%M}"
    dest = db.sauvegarde_gz(os.path.join(BACKUP_DIR, f"pmu_{stamp}.db.gz"))
    _rotation(BACKUP_DIR, "pmu_", 7)
    externe = os.environ.get("PMU_SAUVEGARDE_EXTERNE")
    if externe:
        try:
            os.makedirs(externe, exist_ok=True)
            tmp = os.path.join(externe, f".pmu_{stamp}.db.gz.part")
            shutil.copyfile(dest, tmp)
            os.replace(tmp, os.path.join(externe, f"pmu_{stamp}.db.gz"))
            modeles = os.path.join(os.path.dirname(DB_PATH), "models", "modele_actif.json")
            if os.path.exists(modeles):
                shutil.copy2(modeles, os.path.join(externe, "modele_actif.json"))
            _rotation(externe, "pmu_", int(os.environ.get("PMU_SAUVEGARDE_JOURS", "7")))
        except OSError as e:
            with db.session() as con:
                db.log_sante(con, "ERREUR", "sauvegarde", f"Copie externe impossible ({externe}) : {e}")
    return dest


_VERROU_TELECHARGEMENT = threading.Lock()


def copie_a_telecharger() -> tuple[str, str]:
    """Sauvegarde à la demande pour l'onglet Santé : copie cohérente de la base, compressée, dans un dossier
    temporaire (sur le volume de données, pas en mémoire). Renvoie (chemin du .gz, dossier à effacer après envoi).
    Ne touche pas aux sauvegardes nocturnes. Une seule préparation à la fois (RuntimeError sinon)."""
    if not _VERROU_TELECHARGEMENT.acquire(blocking=False):
        raise RuntimeError("Une sauvegarde est déjà en préparation, réessayez dans un instant.")
    racine = os.path.dirname(DB_PATH)
    for ancien in os.listdir(racine):                 # restes d'un envoi interrompu (> 1 h)
        chemin = os.path.join(racine, ancien)
        if ancien.startswith("telechargement_") and time.time() - os.path.getmtime(chemin) > 3600:
            shutil.rmtree(chemin, ignore_errors=True)
    dossier = tempfile.mkdtemp(prefix="telechargement_", dir=racine)
    try:
        gz = db.sauvegarde_gz(os.path.join(dossier, f"pmu_sauvegarde_{datetime.now():%Y%m%d_%H%M}.db.gz"))
        return gz, dossier
    except Exception:
        shutil.rmtree(dossier, ignore_errors=True)
        raise
    finally:
        _VERROU_TELECHARGEMENT.release()


def envoi_nextcloud_maintenant() -> str:
    """Bouton « Sauvegarder maintenant » : copie fraîche dans un dossier temporaire, envoyée puis effacée. Ne touche
    ni aux 7 copies de la nuit ni au dossier externe. Renvoie le nom du fichier envoyé (NextcloudError sinon)."""
    gz, dossier = copie_a_telecharger()
    try:
        return nextcloud.envoyer(gz)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)


def envoi_nextcloud_programme() -> bool:
    """Envoi Nextcloud aux jours et à l'heure choisis dans l'onglet 💾 Sauvegarde : copie fraîche de la base
    (dossier temporaire, sans toucher aux 7 copies de la nuit), envoyée puis effacée. Faux si une autre copie
    est déjà en préparation (on réessaie à la minute suivante)."""
    try:
        gz, dossier = copie_a_telecharger()
    except RuntimeError:
        return False
    try:
        if nextcloud.sauvegarde_quotidienne(gz):
            with db.session() as con:
                db.log_sante(con, "INFO", "sauvegarde", "Sauvegarde envoyée sur Nextcloud")
    except Exception as e:                     # NextcloudError ou autre : noté dans Santé, le collecteur continue
        with db.session() as con:
            db.log_sante(con, "ERREUR", "sauvegarde", f"Nextcloud : {e}")
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    return True


def nightly() -> None:
    compresser_anciennes_copies()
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
    try:                                              # suivi des sélections reconstitué avec ce modèle
        n = suivi.reconstituer()
        with db.session() as con:
            db.log_sante(con, "INFO", "suivi", f"Suivi des sélections reconstitué : {n} courses")
    except Exception as e:
        log.error("Reconstitution du suivi : %s", traceback.format_exc())
        with db.session() as con:
            db.log_sante(con, "ERREUR", "suivi", f"{type(e).__name__}: {e}")


def modele_incomplet() -> bool:
    """Modèle calculé avant la 2.0.45 : sans la correction des chances de placé."""
    m = model.load()
    return m is not None and "places" not in m


def migrer_rapports_si_besoin() -> None:
    """Bases créées avant la v2.0.7 : la table `rapports_detail` est vide alors que l'archive contient les rapports.
    On recharge l'archive brute (source de vérité) en arrière-plan, puis on reconstitue le suivi."""
    with db.session() as con:
        vide = con.execute("SELECT 1 FROM rapports_detail LIMIT 1").fetchone() is None
        a_des_rapports = con.execute("SELECT 1 FROM rapports LIMIT 1").fetchone() is not None
    if not (vide and a_des_rapports):
        return

    def _job():
        try:
            ingest.ingest_all()
            service.invalidate_state()
            suivi.reconstituer()
            with db.session() as con:
                db.log_sante(con, "INFO", "migration", "Rapports complets rechargés depuis l'archive, suivi reconstitué")
        except Exception as e:
            log.error("Migration des rapports : %s", traceback.format_exc())
            with db.session() as con:
                db.log_sante(con, "ERREUR", "migration", f"{type(e).__name__}: {e}")
    threading.Thread(target=_job, name="migration_rapports", daemon=True).start()


def jours_manquants(jours: int) -> list[date]:
    """Jours des `jours` derniers jours absents à la fois de l'archive et de la base (du plus récent au plus ancien)."""
    en_base = _jours_en_base(jours)
    return [d for d in (date.today() - timedelta(days=i) for i in range(1, jours + 1))
            if d.isoformat() not in en_base and not api.has_raw(RAW_DIR, d, "programme")]


def jours_a_recharger(jours: int) -> list[date]:
    """Jours présents dans l'archive brute mais absents de la base (ex. après la restauration d'une copie
    ancienne) : on les recharge depuis l'archive, sans rien retélécharger."""
    en_base = _jours_en_base(jours)
    return [d for d in (date.today() - timedelta(days=i) for i in range(1, jours + 1))
            if d.isoformat() not in en_base and api.has_raw(RAW_DIR, d, "programme")]


def _jours_en_base(jours: int) -> set[str]:
    with db.session() as con:
        return {r[0] for r in con.execute(
            "SELECT DISTINCT jour FROM courses WHERE arrivee_definitive=1 AND jour >= ?",
            ((date.today() - timedelta(days=jours)).isoformat(),))}


def amorcage(manquants: list[date], a_recharger: list[date] = (), reentrainer: bool = False,
             motif: str = "historique") -> None:
    """Recharge depuis l'archive les jours qui y sont, télécharge les autres, puis réentraîne le modèle
    (toujours après une restauration ; sinon seulement si des jours ont réellement été ajoutés)."""
    total, fait, ajoutes = len(a_recharger) + len(manquants), 0, 0
    try:
        for d in list(a_recharger) + list(manquants):
            try:
                if d in manquants:
                    backfill.fetch_day(d, workers=4)
                with db.session() as con:
                    ingest.ingest_day(con, d)
                    ajoutes += con.execute("SELECT 1 FROM courses WHERE jour=? AND arrivee_definitive=1 LIMIT 1",
                                           (d.isoformat(),)).fetchone() is not None
                    fait += 1
                    _meta_set(con, "amorcage_progression", f"{fait}/{total}")
            except api.PMUError as e:
                log.warning("Amorçage %s : %s", d, e)
        service.invalidate_state()
        if reentrainer or ajoutes:
            retrain()
        with db.session() as con:
            _meta_set(con, "amorcage", "termine")
            if motif == "restauration":
                _meta_set(con, "restauration", "termine")
                db.log_sante(con, "INFO", "restauration", f"Rattrapage après restauration terminé : {ajoutes} jour(s) "
                             "rechargé(s) ou téléchargé(s), modèle réentraîné et suivi reconstitué")
            elif ajoutes:
                db.log_sante(con, "INFO", "amorcage", f"{ajoutes} jour(s) d'historique récupéré(s), modèle réentraîné")
    except Exception as e:
        log.error("Amorçage interrompu : %s", traceback.format_exc())
        with db.session() as con:
            db.log_sante(con, "ERREUR", "amorcage", f"{type(e).__name__}: {e} (reprise au prochain démarrage)")


_rattrapage: Optional[threading.Thread] = None


def lancer_amorcage_si_besoin(motif: str = "historique") -> bool:
    """Complète l'historique là où il a des trous (base vide, sauvegarde ancienne restaurée, serveur resté
    éteint…) : au démarrage, et après une restauration faite depuis l'appli. Ce qui est déjà archivé n'est jamais
    retéléchargé, seulement rechargé. Renvoie False si un rattrapage tourne déjà (on réessaiera plus tard)."""
    global _rattrapage
    if _rattrapage is not None and _rattrapage.is_alive():
        return False
    jours = int(os.environ.get("PMU_HISTORIQUE_JOURS", "365"))
    manquants = jours_manquants(jours) if jours > 0 else []
    a_recharger = jours_a_recharger(jours) if jours > 0 else []
    restauration = motif == "restauration"
    if manquants or a_recharger or restauration:
        log.info("Historique (%s) : %d jour(s) à recharger depuis l'archive, %d à télécharger",
                 motif, len(a_recharger), len(manquants))
        with db.session() as con:
            _meta_set(con, "amorcage", "en_cours")
            _meta_set(con, "amorcage_motif", motif)
            _meta_set(con, "amorcage_progression", f"0/{len(manquants) + len(a_recharger)}")
        _rattrapage = threading.Thread(target=amorcage, args=(manquants, a_recharger, restauration, motif),
                                       name="amorcage", daemon=True)
        _rattrapage.start()
    else:
        with db.session() as con:
            _meta_set(con, "amorcage", "termine")
    return True


def verifier_restauration() -> None:
    """Une restauration faite depuis l'appli (processus web) pose `restauration=a_rattraper` : le collecteur
    oublie ses caches et lance le rattrapage des jours manquants."""
    with db.session() as con:
        demande = _meta_get(con, "restauration") == "a_rattraper"
    if demande:
        service.invalidate_state()
        if lancer_amorcage_si_besoin("restauration"):
            with db.session() as con:
                _meta_set(con, "restauration", "rattrapage")


def _compresser_au_demarrage() -> None:
    n = compresser_anciennes_copies()
    if n:
        with db.session() as con:
            db.log_sante(con, "INFO", "sauvegarde", f"{n} ancienne(s) copie(s) de sauvegarde compressée(s) (≈ 3 fois plus petites)")


def run_forever() -> None:
    db.init()
    threading.Thread(target=_compresser_au_demarrage, name="compression", daemon=True).start()
    lancer_amorcage_si_besoin()
    migrer_rapports_si_besoin()
    last_prog = 0.0
    while True:
        t0 = time.time()
        today = date.today()
        try:
            if time.time() - last_prog > 600:
                service.ensure_programme(today, force=True)
                last_prog = time.time()
            verifier_restauration()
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
                maintenant = datetime.now()
                if nextcloud.a_envoyer(maintenant, _meta_get(con, "nextcloud")) and envoi_nextcloud_programme():
                    _meta_set(con, "nextcloud", maintenant.date().isoformat())
                    con.commit()
                if now.weekday() == 0 and now.hour == 4 and now.minute >= 30 and _meta_get(con, "retrain") != today.isoformat():
                    _meta_set(con, "retrain", today.isoformat())
                    con.commit()
                    retrain()
                if not os.path.exists(os.path.join(os.path.dirname(DB_PATH), "models", "modele_actif.json")) and _meta_get(con, "retrain") is None \
                        and _meta_get(con, "amorcage") == "termine":
                    _meta_set(con, "retrain", "initial")
                    con.commit()
                    retrain()
                elif modele_incomplet() and _meta_get(con, "amorcage") == "termine" and _meta_get(con, "recalcul_places") is None:
                    _meta_set(con, "recalcul_places", today.isoformat())     # une seule fois, sans attendre lundi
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
