"""Restauration d'une sauvegarde depuis l'appli (onglet Santé), sans ligne de commande.

Déroulé, en deux temps pour qu'on voie ce qu'on restaure avant de le faire :
1. `preparer_*` : la copie (fichier envoyé, copie de la nuit sur le serveur ou copie Nextcloud) est décompressée dans
   un dossier de travail puis **vérifiée** (format SQLite, intégrité, tables attendues, aucun déclencheur ni vue,
   au moins une course). Rien n'est encore touché : c'est le « candidat », décrit à l'écran.
2. `appliquer(jeton)` : les pronostics figés et instantanés de cotes **plus récents** de la base actuelle sont repris
   dans la copie (rien de réel n'est perdu), une **copie de sécurité** de la base actuelle est faite (pour annuler),
   puis la copie remplace la base par l'API de sauvegarde SQLite (sûr même pendant que le collecteur tourne).
   Le collecteur voit alors le drapeau `restauration=a_rattraper` et recharge les jours manquants (archive brute,
   sinon PMU), puis réentraîne le modèle et reconstitue le suivi.
"""
from __future__ import annotations

import gzip
import json
import os
import re
import secrets
import shutil
import sqlite3
import threading
import time
from datetime import datetime
from typing import Optional

from . import db, nextcloud
from .config import BACKUP_DIR, DATA_DIR, DB_PATH

TRAVAIL = os.path.join(DATA_DIR, "restauration")
CANDIDAT = os.path.join(TRAVAIL, "candidat.db")
INFOS = os.path.join(TRAVAIL, "candidat.json")
TAILLE_MAX = 8 * 1024 ** 3                    # 8 Go décompressés : bien au-delà de 10 ans d'historique
SECURITE_GARDER = 2                           # copies « avant restauration » gardées
TABLES_REQUISES = {"courses", "partants", "predictions", "meta"}
TABLES_CONNUES = set(re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", db.SCHEMA))
REPRISES = ("predictions", "selections_figees", "cotes_snapshots")   # données réelles jamais recréables

_verrou = threading.Lock()


class RestaurationError(Exception):
    """Message lisible, affiché tel quel dans l'appli."""


def _occupe():
    if not _verrou.acquire(blocking=False):
        raise RestaurationError("Une restauration est déjà en cours de préparation ou d'application. Patientez.")


# ------------------------------------------------------------------ sources disponibles
def _dossier_externe() -> Optional[str]:
    d = os.environ.get("PMU_SAUVEGARDE_EXTERNE") or os.environ.get("PMU_SAUVEGARDE_LECTURE")
    return d if d and os.path.isdir(d) else None


def _date_nom(nom: str) -> Optional[str]:
    m = re.search(r"(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})", nom)
    return f"{m[1]}-{m[2]}-{m[3]} {m[4]}:{m[5]}" if m else None


def copies_serveur() -> list[dict]:
    """Copies présentes sur le serveur : nuits (volume, 7), dossier externe (30), copies de sécurité."""
    out = []
    lieux = [("volume", BACKUP_DIR)] + ([("externe", _dossier_externe())] if _dossier_externe() else [])
    for lieu, dossier in lieux:
        for nom in os.listdir(dossier):
            if not re.fullmatch(r"(pmu|avant_restauration)_\d{8}_\d{4}\.db(\.gz)?", nom):
                continue
            chemin = os.path.join(dossier, nom)
            out.append({"id": f"{lieu}:{nom}", "nom": nom, "date": _date_nom(nom), "taille": os.path.getsize(chemin),
                        "lieu": "Copie de sécurité (avant restauration)" if nom.startswith("avant_")
                        else ("Dossier de sauvegarde externe" if lieu == "externe" else "Volume de données"),
                        "securite": nom.startswith("avant_")})
    return sorted(out, key=lambda c: (c["date"] or "", c["id"]), reverse=True)


def resume() -> dict:
    """État des sauvegardes pour le haut de l'onglet Sauvegarde : dernière copie de chaque lieu, nombre de copies,
    dernier envoi Nextcloud. `a_jour` : une copie de la nuit de moins de 26 h existe."""
    copies = copies_serveur()

    def _lieu(nom_lieu: str, garder: int) -> dict:
        cs = [c for c in copies if c["lieu"] == nom_lieu]
        return {"copies": len(cs), "garder": garder, "derniere": cs[0]["date"] if cs else None,
                "taille": cs[0]["taille"] if cs else None}
    volume = _lieu("Volume de données", 7)
    externe = _lieu("Dossier de sauvegarde externe", int(os.environ.get("PMU_SAUVEGARDE_JOURS", "7")))
    externe["visible"] = _dossier_externe() is not None
    dates = [x["derniere"] for x in (volume, externe) if x["derniere"]]
    derniere = max(dates) if dates else None
    age_h = None
    if derniere:
        age_h = (time.time() - time.mktime(time.strptime(derniere, "%Y-%m-%d %H:%M"))) / 3600
    nc = nextcloud.public()
    try:
        with db.session() as con:
            r = con.execute("SELECT valeur FROM meta WHERE cle='nextcloud'").fetchone()
        deja = r[0] if r else None
    except sqlite3.Error:
        deja = None
    return {"derniere": derniere, "a_jour": age_h is not None and age_h < 26, "volume": volume, "externe": externe,
            "securite": sum(1 for c in copies if c["securite"]),
            "nextcloud": {"actif": nc["actif"], "dernier_envoi": nc["dernier_envoi"],
                          "dernier_resultat": nc["dernier_resultat"], "garder": nc["garder"],
                          "prochain": nextcloud.prochain_envoi(datetime.now(), deja) if nc["actif"] else None}}


def _chemin_serveur(ident: str) -> str:
    """Seuls les identifiants listés par `copies_serveur` sont acceptés (aucun chemin libre)."""
    for c in copies_serveur():
        if c["id"] == ident:
            lieu, nom = ident.split(":", 1)
            return os.path.join(BACKUP_DIR if lieu == "volume" else _dossier_externe(), nom)
    raise RestaurationError("Copie introuvable sur le serveur (elle a peut-être été remplacée par une plus récente).")


def copies_nextcloud() -> list[dict]:
    r = nextcloud.lire()
    if not (r.get("url") and r.get("utilisateur") and r.get("mot_de_passe")):
        raise RestaurationError("Nextcloud n'est pas réglé (voir « Sauvegarde quotidienne sur Nextcloud »).")
    try:
        noms = [n for n in nextcloud._lister(r) if re.fullmatch(r"pmu_\d{8}_\d{4}\.db\.gz", n)]
    except nextcloud.NextcloudError as e:
        raise RestaurationError(str(e))
    return [{"id": n, "nom": n, "date": _date_nom(n)} for n in sorted(noms, reverse=True)]


# ------------------------------------------------------------------ préparation et vérification
def _nettoyer_travail() -> None:
    shutil.rmtree(TRAVAIL, ignore_errors=True)
    os.makedirs(TRAVAIL, exist_ok=True)


def _decompresser(source: str) -> None:
    """Accepte une base SQLite brute ou compressée gzip (reconnue par son contenu, pas par son nom)."""
    with open(source, "rb") as f:
        tete = f.read(16)
    if tete[:2] == b"\x1f\x8b":
        lus = 0
        try:
            with gzip.open(source, "rb") as fi, open(CANDIDAT, "wb") as fo:
                while bloc := fi.read(1024 * 1024):
                    lus += len(bloc)
                    if lus > TAILLE_MAX:
                        raise RestaurationError("Fichier trop gros une fois décompressé : ce n'est pas une sauvegarde PMU Tracker.")
                    fo.write(bloc)
        except (OSError, EOFError):
            raise RestaurationError("Fichier compressé abîmé ou incomplet (téléchargement interrompu ?).")
    elif tete == b"SQLite format 3\x00":
        if os.path.abspath(source) != os.path.abspath(CANDIDAT):
            shutil.copyfile(source, CANDIDAT)
    else:
        raise RestaurationError("Ce fichier n'est pas une sauvegarde PMU Tracker (ni .db, ni .db.gz).")


def _verifier(nom: str, origine: str) -> dict:
    try:
        con = sqlite3.connect(f"file:{CANDIDAT}?mode=ro", uri=True)
        con.execute("PRAGMA trusted_schema=OFF")
        if con.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RestaurationError("La copie est abîmée (contrôle d'intégrité SQLite en échec) : choisissez-en une autre.")
        objets = con.execute("SELECT type, name FROM sqlite_master").fetchall()
        tables = {n for t, n in objets if t == "table"}
        if not TABLES_REQUISES <= tables:
            raise RestaurationError("Base SQLite valide, mais ce n'est pas une base PMU Tracker (tables manquantes).")
        etrangers = [n for t, n in objets if t in ("trigger", "view")
                     or (t == "table" and n not in TABLES_CONNUES and not n.startswith("sqlite_"))]
        if etrangers:
            raise RestaurationError(f"La copie contient des éléments inconnus ({', '.join(etrangers[:3])}) : refusée par prudence.")
        nb, du, au = con.execute("SELECT COUNT(*), MIN(jour), MAX(jour) FROM courses WHERE arrivee_definitive=1").fetchone()
        npred, dpred = con.execute("SELECT COUNT(*), MAX(fige_a) FROM predictions").fetchone()
        con.close()
    except sqlite3.DatabaseError as e:
        raise RestaurationError(f"Copie illisible ({e}) : choisissez-en une autre.")
    if not nb:
        raise RestaurationError("Cette copie ne contient aucune course terminée : rien à restaurer.")
    with db.session() as cur:
        anb, adu, aau = cur.execute(
            "SELECT COUNT(*), MIN(jour), MAX(jour) FROM courses WHERE arrivee_definitive=1").fetchone()
    return {"jeton": secrets.token_hex(8), "nom": nom, "origine": origine, "date_copie": _date_nom(nom),
            "taille": os.path.getsize(CANDIDAT), "courses": nb, "du": du, "au": au, "pronostics": npred,
            "dernier_pronostic": dpred, "actuelle": {"courses": anb, "du": adu, "au": aau}, "prepare_a": int(time.time())}


def _finaliser(nom: str, origine: str) -> dict:
    infos = _verifier(nom, origine)
    with open(INFOS, "w", encoding="utf-8") as f:
        json.dump(infos, f)
    return infos


def _preparer(nom: str, origine: str, remplir) -> dict:
    _occupe()
    try:
        _nettoyer_travail()
        remplir()
        return _finaliser(nom, origine)
    except Exception:
        _nettoyer_travail()
        raise
    finally:
        _verrou.release()


def preparer_serveur(ident: str) -> dict:
    chemin = _chemin_serveur(ident)
    return _preparer(os.path.basename(chemin), "serveur", lambda: _decompresser(chemin))


def preparer_nextcloud(nom: str) -> dict:
    if nom not in {c["id"] for c in copies_nextcloud()}:
        raise RestaurationError("Copie introuvable sur Nextcloud.")

    def _remplir():
        brut = os.path.join(TRAVAIL, "nextcloud.gz")
        try:
            nextcloud.telecharger(nom, brut)
        except nextcloud.NextcloudError as e:
            raise RestaurationError(str(e))
        _decompresser(brut)
        os.remove(brut)
    return _preparer(nom, "nextcloud", _remplir)


def preparer_fichier(nom: str, chemin: str) -> dict:
    """Fichier envoyé depuis le navigateur (déjà écrit sur disque par le serveur web)."""
    nom = os.path.basename(nom or "fichier envoyé")[:120]
    return _preparer(nom, "fichier", lambda: _decompresser(chemin))


def candidat() -> Optional[dict]:
    if os.path.exists(INFOS) and os.path.exists(CANDIDAT):
        with open(INFOS, encoding="utf-8") as f:
            return json.load(f)
    return None


def abandonner() -> None:
    _occupe()
    try:
        _nettoyer_travail()
    finally:
        _verrou.release()


# ------------------------------------------------------------------ application
def _reprendre_recent(chemin_candidat: str) -> dict:
    """Ajoute à la copie les pronostics figés, sélections figées et cotes de la base actuelle qu'elle n'a pas.
    Ces données ont été enregistrées avant les départs : on ne pourrait jamais les recréer."""
    db.init(chemin_candidat)                       # tables apparues depuis la copie (anciennes versions)
    con = sqlite3.connect(chemin_candidat, timeout=60)
    repris = {}
    try:
        con.execute("PRAGMA trusted_schema=OFF")
        con.execute("ATTACH DATABASE ? AS actuelle", (DB_PATH,))
        for t in REPRISES:
            avant = con.total_changes
            con.execute(f"INSERT OR IGNORE INTO main.{t} SELECT * FROM actuelle.{t}")
            repris[t] = con.total_changes - avant
        con.commit()
        con.execute("DETACH DATABASE actuelle")
    except sqlite3.DatabaseError as e:
        con.rollback()
        repris["erreur"] = str(e)                   # base actuelle illisible : on restaure quand même
    finally:
        con.close()
    return repris


def _copie_securite() -> str:
    dest = db.sauvegarde_gz(os.path.join(BACKUP_DIR, f"avant_restauration_{time.strftime('%Y%m%d_%H%M')}.db.gz"))
    anciennes = sorted(n for n in os.listdir(BACKUP_DIR) if n.startswith("avant_restauration_"))
    for n in anciennes[:-SECURITE_GARDER]:
        os.remove(os.path.join(BACKUP_DIR, n))
    return os.path.basename(dest)


def appliquer(jeton: str) -> dict:
    _occupe()
    try:
        infos = candidat()
        if not infos or infos.get("jeton") != jeton:
            raise RestaurationError("La copie à restaurer a changé ou n'est plus prête : vérifiez-la à nouveau.")
        try:                                        # d'abord (≈ 5 s) : ce qui est écrit pendant ce temps est repris
            securite = _copie_securite()
        except sqlite3.DatabaseError:
            securite = None                         # base actuelle abîmée : rien à sauver, on continue
        # Pendant la reprise, la base actuelle est verrouillée en écriture : le collecteur attend (il réessaie
        # jusqu'à 30 s) au lieu d'écrire dans une base qui va être remplacée ; le remplacement prend le verrou
        # aussitôt après, et les écritures en attente arrivent dans la base restaurée. Aucune n'est perdue.
        verrou = sqlite3.connect(DB_PATH, timeout=60, isolation_level=None)
        try:
            verrou.execute("BEGIN IMMEDIATE")
            repris = _reprendre_recent(CANDIDAT)
        finally:
            if verrou.in_transaction:
                verrou.execute("COMMIT")
            verrou.close()
        src, dst = sqlite3.connect(CANDIDAT), sqlite3.connect(DB_PATH, timeout=60)
        try:
            src.backup(dst)                         # remplacement complet, verrouillé, sûr pendant le service
        except sqlite3.DatabaseError as e:
            raise RestaurationError(f"Remplacement impossible ({e}) : la base actuelle n'a pas été modifiée. "
                                    "Réessayez dans une minute.")
        finally:
            src.close()
            dst.close()
        db.init()
        bilan = {"restaure": infos["nom"], "courses": infos["courses"], "au": infos["au"],
                 "repris": repris, "copie_securite": securite}
        with db.session() as con:
            con.execute("INSERT OR REPLACE INTO meta(cle, valeur) VALUES ('restauration', 'a_rattraper')")
            con.execute("INSERT OR REPLACE INTO meta(cle, valeur) VALUES ('restauration_bilan', ?)", (json.dumps(bilan),))
            db.log_sante(con, "INFO", "restauration",
                         f"Copie {infos['nom']} restaurée ({infos['courses']} courses jusqu'au {infos['au']}) ; "
                         f"copie de sécurité : {securite or 'impossible'} ; rattrapage des jours manquants demandé")
        _nettoyer_travail()
        from . import service
        service.invalidate_state()
        return bilan
    finally:
        _verrou.release()
