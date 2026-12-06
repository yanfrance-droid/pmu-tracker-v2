"""Sauvegarde facultative vers Nextcloud (WebDAV), réglée depuis l'appli : jours de la semaine et heure au choix
(par défaut tous les jours à 03:00).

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
          "jours": [0, 1, 2, 3, 4, 5, 6], "heure": "03:00", "dernier_envoi": None, "dernier_resultat": None}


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
    for k in ("actif", "url", "utilisateur", "dossier", "garder", "jours", "heure"):
        if k in changes and changes[k] is not None:
            r[k] = changes[k]
    if "url" in changes and changes["url"]:
        dossier_url = dossier_de_adresse(str(changes["url"]))
        if dossier_url:                        # lien collé avec le dossier : il prime sur la case « Dossier »
            r["dossier"] = dossier_url
    r["url"], user_url = normalise_adresse(str(r["url"]))
    verifie_adresse(r["url"])
    r["utilisateur"] = str(r["utilisateur"]).strip() or user_url
    if (r["url"], r["utilisateur"]) != avant:
        r["mot_de_passe"] = ""                 # sécurité : jamais d'envoi du mot de passe vers une autre adresse
    if changes.get("mot_de_passe"):            # vide = on garde l'ancien (même adresse)
        r["mot_de_passe"] = changes["mot_de_passe"]
    r["dossier"] = urllib.parse.unquote(str(r["dossier"] or "PMU-Tracker")).strip("/ ") or "PMU-Tracker"
    r["garder"] = max(1, min(365, int(r.get("garder") or 30)))
    r["actif"] = bool(r["actif"])
    r["jours"] = verifie_jours(r["jours"])
    r["heure"] = verifie_heure(r["heure"])
    ecrire(r)
    return public(r)


JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def verifie_jours(jours) -> list[int]:
    """Jours d'envoi : 0 = lundi … 6 = dimanche. Au moins un jour."""
    j = sorted({int(x) for x in (jours or [])})
    if not j or j[0] < 0 or j[-1] > 6:
        raise ValueError("cochez au moins un jour de sauvegarde")
    return j


def verifie_heure(heure) -> str:
    """Heure d'envoi « HH:MM » (00:00 à 23:59)."""
    m = re.fullmatch(r"\s*(\d{1,2})[:hH](\d{2})?\s*", str(heure or ""))
    if not m or int(m.group(1)) > 23 or int(m.group(2) or 0) > 59:
        raise ValueError("l'heure de sauvegarde doit être de la forme 03:00")
    return f"{int(m.group(1)):02d}:{int(m.group(2) or 0):02d}"


def a_envoyer(maintenant, deja_fait: Optional[str], r: Optional[dict] = None) -> bool:
    """Vrai si l'envoi programmé est dû : option activée, jour coché, heure atteinte, pas encore fait ce jour-là
    (`deja_fait` = date ISO du dernier envoi programmé). Serveur arrêté à l'heure prévue : envoi à son retour,
    le même jour."""
    r = r or lire()
    if not r.get("actif") or deja_fait == maintenant.date().isoformat():
        return False
    try:
        jours, heure = verifie_jours(r.get("jours", DEFAUT["jours"])), verifie_heure(r.get("heure", DEFAUT["heure"]))
    except (TypeError, ValueError):
        return False
    return maintenant.weekday() in jours and f"{maintenant:%H:%M}" >= heure


def prochain_envoi(maintenant, deja_fait: Optional[str], r: Optional[dict] = None) -> Optional[str]:
    """Date et heure du prochain envoi programmé (« AAAA-MM-JJ HH:MM »), pour l'onglet Sauvegarde. Si l'envoi du
    jour est dû mais pas encore fait (serveur arrêté…), c'est maintenant."""
    from datetime import timedelta
    r = r or lire()
    if not r.get("actif"):
        return None
    if a_envoyer(maintenant, deja_fait, r):
        return f"{maintenant:%Y-%m-%d %H:%M}"
    try:
        jours, heure = verifie_jours(r.get("jours", DEFAUT["jours"])), verifie_heure(r.get("heure", DEFAUT["heure"]))
    except (TypeError, ValueError):
        return None
    for i in range(0, 8):
        d = maintenant.date() + timedelta(days=i)
        if d.weekday() in jours and (i > 0 or (f"{maintenant:%H:%M}" < heure and deja_fait != d.isoformat())):
            return f"{d.isoformat()} {heure}"
    return None


def normalise_adresse(url: str) -> tuple[str, str]:
    """Accepte l'adresse telle qu'on la copie depuis le navigateur ou l'adresse WebDAV de Nextcloud
    (…/index.php/apps/files, …/remote.php/dav/files/IDENTIFIANT/) : renvoie (adresse de base, identifiant trouvé)."""
    url = url.strip()
    if not url:
        return "", ""
    if not re.match(r"^https?://", url, re.I):
        # adresse locale (192.168…, 10…, 172.16-31…, nom sans point) : un Nextcloud chez soi répond en général en http
        hote = re.split(r"[/:?]", url, maxsplit=1)[0]
        local = re.match(r"^(192\.168|10|172\.(1[6-9]|2\d|3[01]))\.", hote) or (hote and "." not in hote)
        url = ("http://" if local else "https://") + url
    user = ""
    m = re.match(r"^(https?://.+?)/(?:index\.php(?:/|$)|remote\.php/(?:dav/files/([^/]+)|webdav)|apps/|login)", url, re.I)
    if m:
        url = m.group(1)
        user = urllib.parse.unquote(m.group(2) or "")
    return url.rstrip("/"), user


def dossier_de_adresse(url: str) -> str:
    """Dossier contenu dans un lien collé depuis Nextcloud : « …/apps/files/…?dir=/A/B » (barre d'adresse du
    navigateur ouvert sur le dossier) ou « …/remote.php/dav/files/IDENTIFIANT/A/B » (WebDAV). '' sinon."""
    url = (url or "").strip()
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url if "://" in url else "http://" + url).query)
    if q.get("dir"):
        return q["dir"][0].strip("/ ")
    m = re.search(r"/remote\.php/dav/files/[^/]+/(.+)$", url.split("?")[0], re.I)
    return urllib.parse.unquote(m.group(1)).strip("/ ") if m else ""


def verifie_adresse(url: str) -> None:
    """Refuse tout de suite une adresse qui ne peut pas être celle d'un serveur (au lieu d'un plantage plus tard)."""
    if not url:
        return
    hote = urllib.parse.urlsplit(url).hostname or ""
    if not hote or re.search(r"[\s%]", url) or not re.match(r"^[A-Za-z0-9.-]+$", hote):
        raise ValueError("la case « Adresse » attend l'adresse du serveur Nextcloud, par exemple "
                         "http://192.168.0.59:8080 (le nom du dossier va dans la case « Dossier »). Le plus simple : "
                         "collez le lien de votre navigateur ouvert sur le dossier voulu, l'appli s'occupe du reste.")


# ------------------------------------------------------------------ WebDAV

def _base(r: dict) -> str:
    if not (r["url"] and r["utilisateur"] and r["mot_de_passe"]):
        raise NextcloudError("Adresse, utilisateur et mot de passe d'application sont nécessaires.")
    u = urllib.parse.quote(r["utilisateur"], safe="")
    return f"{r['url']}/remote.php/dav/files/{u}"


def _requete(r: dict, methode: str, url: str, data: Optional[bytes] = None,
             headers: Optional[dict] = None) -> urllib.request.Request:
    h = {"Authorization": "Basic " + base64.b64encode(f"{r['utilisateur']}:{r['mot_de_passe']}".encode()).decode(),
         "User-Agent": "PMU-Tracker"}
    h.update(headers or {})
    return urllib.request.Request(url, data=data, method=methode, headers=h)


def _erreur_reseau(e: Exception) -> NextcloudError:
    raison = str(getattr(e, "reason", e))
    if "CERTIFICATE" in raison.upper() or "SSL" in raison.upper():
        return NextcloudError("Certificat HTTPS refusé : l'adresse doit avoir un certificat valide "
                              "(Let's Encrypt…) ; sur le réseau local, essayez l'adresse en http://")
    return NextcloudError(f"Nextcloud injoignable depuis le serveur ({raison}) : vérifiez l'adresse "
                          "et que le serveur peut l'atteindre.")


def _req(r: dict, methode: str, url: str, data: Optional[bytes] = None, headers: Optional[dict] = None,
         timeout: int = 120) -> tuple[int, bytes]:
    try:
        with urllib.request.urlopen(_requete(r, methode, url, data, headers), timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (urllib.error.URLError, OSError) as e:
        raise _erreur_reseau(e) from e
    except ValueError as e:                    # adresse ou dossier impossible (espaces, caractères interdits…)
        raise NextcloudError(f"Adresse ou dossier invalide ({e}) : vérifiez la case « Adresse » "
                             "(ex. http://192.168.0.59:8080) et la case « Dossier ».") from e


def telecharger(nom: str, dest: str, r: Optional[dict] = None) -> None:
    """Récupère une sauvegarde du dossier Nextcloud vers `dest`, au fil de l'eau (pas tout en mémoire)."""
    r = r or lire()
    try:
        with urllib.request.urlopen(_requete(r, "GET", _dossier(r) + "/" + urllib.parse.quote(nom)), timeout=600) as resp,                 open(dest, "wb") as f:
            shutil.copyfileobj(resp, f, 1024 * 1024)
    except urllib.error.HTTPError as e:
        _verifie(e.code, "Téléchargement de la sauvegarde")
    except (urllib.error.URLError, OSError) as e:
        raise _erreur_reseau(e) from e


def _verifie(code: int, quoi: str) -> None:
    if code == 401:
        raise NextcloudError(
            "Identifiants refusés par Nextcloud. Avec la double authentification (2FA), votre mot de passe habituel "
            "ne fonctionne pas : créez un mot de passe d'application (Paramètres personnels → Sécurité → "
            "« Créer un nouveau mot de passe d'application »). L'identifiant est votre nom d'utilisateur Nextcloud, "
            "pas forcément votre e-mail.")
    if code == 403:
        raise NextcloudError("Accès refusé par Nextcloud : trop d'essais ratés (attendez quelques minutes avant de "
                             "réessayer) ou droits insuffisants sur le dossier.")
    if code == 404:
        raise NextcloudError("Adresse introuvable : vérifiez l'adresse (celle de la page d'accueil de votre Nextcloud) "
                             "et l'identifiant (Fichiers → Paramètres de Fichiers → WebDAV).")
    if code == 507:
        raise NextcloudError("Espace Nextcloud plein (quota atteint) : libérez de la place ou gardez moins de copies.")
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
    """Envoie la sauvegarde (compressée si elle ne l'est pas déjà), puis ne garde que les `garder` plus récentes."""
    r = r or lire()
    nom = "pmu_" + time.strftime("%Y%m%d_%H%M") + ".db.gz"
    with tempfile.TemporaryDirectory() as tmp:
        with open(chemin_db, "rb") as f:
            deja_gz = f.read(2) == b"\x1f\x8b"
        gz = chemin_db if deja_gz else os.path.join(tmp, nom)
        if not deja_gz:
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
    """Appelée par le collecteur aux jours et à l'heure choisis. Ne fait rien si l'option n'est pas activée."""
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
