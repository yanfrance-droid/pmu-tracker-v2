"""Sauvegarde quotidienne facultative vers Nextcloud (WebDAV), réglée depuis l'appli.

Réglages dans data/reglages.json (hors base, donc jamais inclus dans les sauvegardes elles-mêmes).
Le mot de passe n'est jamais renvoyé par l'API : utiliser un « mot de passe d'application » Nextcloud
(Paramètres personnels → Sécurité → Créer un mot de passe d'application), révocable à tout moment.
"""
from __future__ import annotations

import base64
import gzip
import json
import os
import re
import shutil
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

from .config import DATA_DIR

REGLAGES = os.path.join(DATA_DIR, "reglages.json")
DEFAUT = {"actif": False, "url": "", "utilisateur": "", "mot_de_passe": "", "dossier": "PMU-Tracker", "garder": 30,
          "dernier_envoi": None, "dernier_resultat": None}


class NextcloudError(Exception):
    pass


# ------------------------------------------------------------------ réglages

def lire() -> dict:
    r = dict(DEFAUT)
    if os.path.exists(REGLAGES):
        with open(REGLAGES, encoding="utf-8") as f:
            r.update(json.load(f).get("nextcloud", {}))
    return r


def ecrire(r: dict) -> None:
    tout = {}
    if os.path.exists(REGLAGES):
        with open(REGLAGES, encoding="utf-8") as f:
            tout = json.load(f)
    tout["nextcloud"] = r
    tmp = REGLAGES + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(tout, f, ensure_ascii=False, indent=1)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, REGLAGES)


def public(r: Optional[dict] = None) -> dict:
    """Réglages sans le mot de passe (pour l'interface)."""
    r = r or lire()
    return {k: v for k, v in r.items() if k != "mot_de_passe"} | {"mot_de_passe_enregistre": bool(r.get("mot_de_passe"))}


def mettre_a_jour(changes: dict) -> dict:
    r = lire()
    avant = (r["url"], r["utilisateur"])
    for k in ("actif", "url", "utilisateur", "dossier", "garder"):
        if k in changes and changes[k] is not None:
            r[k] = changes[k]
    r["url"] = str(r["url"]).strip().rstrip("/")
    if r["url"] and not re.match(r"^https?://", r["url"]):
        r["url"] = "https://" + r["url"]
    r["utilisateur"] = str(r["utilisateur"]).strip()
    if (r["url"], r["utilisateur"]) != avant:
        r["mot_de_passe"] = ""                 # sécurité : jamais d'envoi du mot de passe vers une autre adresse
    if changes.get("mot_de_passe"):            # vide = on garde l'ancien (même adresse)
        r["mot_de_passe"] = changes["mot_de_passe"]
    r["dossier"] = str(r["dossier"] or "PMU-Tracker").strip("/ ") or "PMU-Tracker"
    r["garder"] = max(1, min(365, int(r.get("garder") or 30)))
    r["actif"] = bool(r["actif"])
    ecrire(r)
    return public(r)


# ------------------------------------------------------------------ WebDAV

def _base(r: dict) -> str:
    if not (r["url"] and r["utilisateur"] and r["mot_de_passe"]):
        raise NextcloudError("Adresse, utilisateur et mot de passe d'application sont nécessaires.")
    u = urllib.parse.quote(r["utilisateur"], safe="")
    return f"{r['url']}/remote.php/dav/files/{u}"


def _req(r: dict, methode: str, url: str, data: Optional[bytes] = None, headers: Optional[dict] = None,
         timeout: int = 120) -> tuple[int, bytes]:
    h = {"Authorization": "Basic " + base64.b64encode(f"{r['utilisateur']}:{r['mot_de_passe']}".encode()).decode(),
         "User-Agent": "PMU-Tracker"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=methode, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (urllib.error.URLError, OSError) as e:
        raise NextcloudError(f"Nextcloud injoignable : {getattr(e, 'reason', e)}")


def _verifie(code: int, quoi: str) -> None:
    if code in (401, 403):
        raise NextcloudError("Identifiants refusés par Nextcloud (vérifiez l'utilisateur et le mot de passe d'application).")
    if code >= 400:
        raise NextcloudError(f"{quoi} : erreur HTTP {code}")


def _dossier(r: dict) -> str:
    return _base(r) + "/" + "/".join(urllib.parse.quote(p) for p in r["dossier"].split("/"))


def _creer_dossier(r: dict) -> None:
    chemin = _base(r)
    for p in r["dossier"].split("/"):
        chemin += "/" + urllib.parse.quote(p)
        code, _ = _req(r, "MKCOL", chemin)
        if code not in (201, 405):           # 405 = existe déjà
            _verifie(code, "Création du dossier")


def _lister(r: dict) -> list[str]:
    code, body = _req(r, "PROPFIND", _dossier(r) + "/", headers={"Depth": "1"})
    _verifie(code, "Lecture du dossier")
    noms = re.findall(r"<[a-zA-Z]*:?href>([^<]+)</[a-zA-Z]*:?href>", body.decode("utf-8", "replace"))
    return sorted({urllib.parse.unquote(h.rstrip("/").rsplit("/", 1)[-1]) for h in noms})


def tester(r: Optional[dict] = None) -> str:
    r = r or lire()
    _creer_dossier(r)
    url = _dossier(r) + "/.test_pmu_tracker"
    code, _ = _req(r, "PUT", url, data=b"ok", timeout=30)
    _verifie(code, "Écriture d'un fichier de test")
    _req(r, "DELETE", url, timeout=30)
    return f"Connexion réussie : dossier « {r['dossier']} » accessible en écriture."


def envoyer(chemin_db: str, r: Optional[dict] = None) -> str:
    """Compresse la sauvegarde et l'envoie, puis ne garde que les `garder` plus récentes."""
    r = r or lire()
    nom = "pmu_" + time.strftime("%Y%m%d_%H%M") + ".db.gz"
    with tempfile.TemporaryDirectory() as tmp:
        gz = os.path.join(tmp, nom)
        with open(chemin_db, "rb") as fi, gzip.open(gz, "wb", compresslevel=6) as fo:
            shutil.copyfileobj(fi, fo)
        _creer_dossier(r)
        with open(gz, "rb") as f:
            code, _ = _req(r, "PUT", _dossier(r) + "/" + nom, data=f.read(), timeout=600)
        _verifie(code, "Envoi de la sauvegarde")
    anciens = [n for n in _lister(r) if n.startswith("pmu_") and n.endswith(".db.gz")]
    for n in anciens[:-r["garder"]]:
        _req(r, "DELETE", _dossier(r) + "/" + urllib.parse.quote(n))
    return nom


def sauvegarde_quotidienne(chemin_db: str) -> Optional[str]:
    """Appelée chaque nuit par le collecteur. Ne fait rien si l'option n'est pas activée."""
    r = lire()
    if not r["actif"]:
        return None
    try:
        nom = envoyer(chemin_db, r)
        r["dernier_resultat"] = f"OK : {nom}"
    except NextcloudError as e:
        r["dernier_resultat"] = f"ÉCHEC : {e}"
        raise
    finally:
        r["dernier_envoi"] = int(time.time() * 1000)
        ecrire(r)
    return nom
