"""Serveur web : API JSON + appli mobile (PWA) servie en fichiers statiques."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import tempfile
import time
import urllib.parse
from datetime import date

from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask

from pmutracker.config import DATA_DIR
from pmutracker import __version__, api, bilan, collector, db, model, nextcloud, restauration, service, suivi

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

app = FastAPI(title="PMU Tracker", version=__version__, docs_url=None, redoc_url=None)
db.init()
service.APPELS_RAPIDES = True          # une page ne doit jamais attendre longtemps le PMU


@app.exception_handler(api.PMUError)
async def pmu_error(_, exc: api.PMUError):
    return JSONResponse(status_code=503, content={"erreur": f"Données PMU indisponibles : {exc}"})


@app.get("/api/programme")
def programme(jour: str = Query(default=None)):
    d = date.fromisoformat(jour) if jour else date.today()
    return {"jour": d.isoformat(), **service.programme_view(d)}


@app.get("/api/course/{course_id}")
def course(course_id: str, refresh: bool = False):
    try:
        return service.course_view(course_id, refresh=refresh)
    except KeyError:
        raise HTTPException(404, "Course inconnue")


@app.get("/api/course/{course_id}/selections")
def course_selections(course_id: str):
    try:
        return service.selections_view(course_id)
    except KeyError:
        raise HTTPException(404, "Course inconnue")


@app.post("/api/ticket/proba")
def ticket_proba(t: dict = Body(...)):
    try:
        return service.ticket_proba(t["course_id"], t["type"], [int(n) for n in t.get("nums", [])])
    except KeyError:
        raise HTTPException(404, "Course inconnue")
    except (TypeError, ValueError) as e:
        raise HTTPException(400, str(e))


@app.get("/api/suivi")
def get_suivi(source: str = "direct", jours: int | None = None, groupe: str | None = None):
    if source not in ("direct", "reconstitue"):
        raise HTTPException(400, "source : direct ou reconstitue")
    return suivi.statistiques(source, jours or None, groupe or None)


@app.get("/api/bilan")
def get_bilan(jours: int | None = None):
    return bilan.bilan(jours)


@app.get("/api/modele")
def get_modele():
    m = model.load()
    if not m:
        return {"statut": "absent"}
    return {k: v for k, v in m.items() if k != "modeles"}


@app.get("/api/sante")
def sante():
    with db.session() as con:
        hb = con.execute("SELECT valeur FROM meta WHERE cle='heartbeat'").fetchone()
        err = [dict(r) for r in con.execute("SELECT * FROM sante ORDER BY ts DESC LIMIT 20")]
        nb = con.execute("SELECT COUNT(*), MIN(jour), MAX(jour) FROM courses WHERE arrivee_definitive=1").fetchone()
        np_ = con.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
        am = {r[0]: r[1] for r in con.execute(
            "SELECT cle, valeur FROM meta WHERE cle IN ('amorcage', 'amorcage_progression', 'amorcage_motif', "
            "'restauration', 'restauration_bilan')")}
    age = int(time.time() - int(hb[0])) if hb else None
    m = model.load()
    return {
        "version": __version__,
        "collecteur": {"dernier_signe_de_vie_s": age, "ok": age is not None and age < 300},
        "base": {"courses_terminees": nb[0], "du": nb[1], "au": nb[2], "predictions_figees": np_},
        "historique": {"etat": am.get("amorcage"), "progression": am.get("amorcage_progression"),
                       "motif": am.get("amorcage_motif")},
        "restauration": {"etat": am.get("restauration"), "bilan": _json(am.get("restauration_bilan"))},
        "modele": {"version": (m or {}).get("version"),
                   "statuts": {g: v.get("statut") for g, v in (m or {}).get("groupes", {}).items()}},
        "journal": err,
    }


# ------------------------------------------------------------------ réglages : sauvegarde Nextcloud
@app.get("/api/reglages/nextcloud")
def get_nextcloud():
    return nextcloud.public()


@app.post("/api/reglages/nextcloud")
def set_nextcloud(reglages: dict = Body(...)):
    try:
        return nextcloud.mettre_a_jour(reglages)
    except (TypeError, ValueError) as e:
        raise HTTPException(400, f"Réglage invalide : {e}")


@app.post("/api/reglages/nextcloud/tester")
def test_nextcloud():
    try:
        return {"ok": True, "message": nextcloud.tester()}
    except nextcloud.NextcloudError as e:
        return {"ok": False, "message": str(e)}
    except Exception as e:                     # jamais de page « Internal Server Error » : un message lisible
        return {"ok": False, "message": f"Échec inattendu du test : {e}"}


@app.post("/api/reglages/nextcloud/maintenant")
def nextcloud_maintenant():
    try:
        nom = collector.envoi_nextcloud_maintenant()        # copie temporaire : les copies de la nuit restent intactes
        r = nextcloud.lire()
        r["dernier_envoi"], r["dernier_resultat"] = int(time.time() * 1000), f"OK : {nom}"
        nextcloud.ecrire(r)
        return {"ok": True, "message": f"Sauvegarde envoyée : {nom}"}
    except nextcloud.NextcloudError as e:
        return {"ok": False, "message": str(e)}
    except Exception as e:
        return {"ok": False, "message": f"Échec inattendu de l'envoi : {e}"}


# ------------------------------------------------------------------ sauvegarde sur l'appareil
@app.get("/api/sauvegarde/telecharger")
def sauvegarde_telecharger():
    """Copie à jour de la base, compressée, enregistrée par le navigateur (PC ou téléphone)."""
    try:
        gz, dossier = collector.copie_a_telecharger()
    except RuntimeError as e:
        raise HTTPException(429, str(e))
    return FileResponse(gz, media_type="application/gzip", filename=os.path.basename(gz),
                        headers={"Cache-Control": "no-store"},
                        background=BackgroundTask(shutil.rmtree, dossier, ignore_errors=True))


# ------------------------------------------------------------------ restauration d'une sauvegarde
def _json(txt):
    try:
        return json.loads(txt) if txt else None
    except ValueError:
        return None


def _restauration(f, *args):
    try:
        return f(*args)
    except restauration.RestaurationError as e:
        raise HTTPException(400, str(e))


@app.get("/api/restauration")
def restauration_etat():
    return {"candidat": restauration.candidat(), "serveur": restauration.copies_serveur()}


@app.get("/api/sauvegarde/etat")
def sauvegarde_etat():
    return restauration.resume()


@app.get("/api/restauration/nextcloud")
def restauration_nextcloud():
    return {"copies": _restauration(restauration.copies_nextcloud)}


@app.post("/api/restauration/preparer")
def restauration_preparer(choix: dict = Body(...)):
    if choix.get("source") == "serveur":
        return _restauration(restauration.preparer_serveur, str(choix.get("id", "")))
    if choix.get("source") == "nextcloud":
        return _restauration(restauration.preparer_nextcloud, str(choix.get("id", "")))
    raise HTTPException(400, "source : serveur ou nextcloud")


@app.put("/api/restauration/fichier")
async def restauration_fichier(request: Request):
    """Fichier envoyé tel quel dans le corps (pas de formulaire) : écrit sur disque au fil de l'eau, puis vérifié."""
    fd, tmp = tempfile.mkstemp(prefix="envoi_", dir=DATA_DIR)
    try:
        total = 0
        with os.fdopen(fd, "wb") as f:
            async for m in request.stream():
                total += len(m)
                if total > restauration.TAILLE_MAX:
                    raise HTTPException(413, "Fichier trop gros pour être une sauvegarde PMU Tracker.")
                f.write(m)
        if not total:
            raise HTTPException(400, "Fichier vide.")
        nom = urllib.parse.unquote(request.headers.get("x-nom-fichier", ""))
        return await asyncio.to_thread(_restauration, restauration.preparer_fichier, nom, tmp)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


@app.post("/api/restauration/appliquer")
def restauration_appliquer(choix: dict = Body(...)):
    return _restauration(restauration.appliquer, str(choix.get("jeton", "")))


@app.post("/api/restauration/abandonner")
def restauration_abandonner():
    _restauration(restauration.abandonner)
    return {"ok": True}


@app.get("/healthz")
def healthz():
    with db.session() as con:
        con.execute("SELECT 1")
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC, "index.html"), headers={"Cache-Control": "no-cache"})


@app.get("/sw.js")
def sw():
    # le nom des caches porte la version : chaque mise à jour remplace l'ancienne interface sur les téléphones
    with open(os.path.join(STATIC, "sw.js"), encoding="utf-8") as f:
        js = f.read().replace("__VERSION__", __version__)
    return Response(js, media_type="application/javascript", headers={"Cache-Control": "no-cache"})


@app.middleware("http")
async def revalider_statiques(request, call_next):
    """Les fichiers de l'appli sont revalidés à chaque chargement (ETag, réponse 304 si inchangés) : une mise à jour
    du serveur est visible tout de suite, sans vieux app.js resté dans le cache du navigateur."""
    reponse = await call_next(request)
    if request.url.path.startswith("/static/"):
        reponse.headers["Cache-Control"] = "no-cache"
    return reponse


app.mount("/static", StaticFiles(directory=STATIC), name="static")
