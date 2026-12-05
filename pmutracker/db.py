"""Base SQLite structurée (compacte, indexée, versionnée)."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager

from .config import DB_PATH

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS courses (
    course_id TEXT PRIMARY KEY,          -- AAAAMMJJ_Rn_Cn
    jour TEXT NOT NULL,                  -- AAAA-MM-JJ
    reunion INTEGER NOT NULL, course INTEGER NOT NULL,
    hippodrome TEXT, hippodrome_code TEXT, pays TEXT,
    libelle TEXT, depart_ts INTEGER,     -- ms epoch
    discipline TEXT, specialite TEXT, groupe TEXT,   -- groupe : TROT / PLAT / OBSTACLE
    distance INTEGER, corde TEXT, depart_type TEXT, allocation INTEGER,
    nb_partants INTEGER, categorie TEXT, conditions TEXT, terrain TEXT,
    quinte INTEGER, paris TEXT, statut TEXT,
    arrivee TEXT,                        -- JSON liste des numéros dans l'ordre (aplatie)
    arrivee_definitive INTEGER DEFAULT 0,
    updated_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_courses_jour ON courses(jour);

CREATE TABLE IF NOT EXISTS partants (
    course_id TEXT NOT NULL, num INTEGER NOT NULL,
    cheval_id TEXT, nom TEXT, age INTEGER, sexe TEXT,
    jockey TEXT, jockey_key TEXT, entraineur TEXT, entraineur_key TEXT, proprietaire TEXT, ecurie TEXT,
    musique TEXT, ferrure TEXT, oeilleres TEXT, poids REAL, place_corde INTEGER, handicap_distance INTEGER,
    handicap_valeur REAL, avis TEXT, driver_change INTEGER, statut TEXT,
    nb_courses INTEGER, nb_victoires INTEGER, nb_places INTEGER, nb_2e INTEGER, nb_3e INTEGER,
    gains_carriere REAL, gains_annee REAL,
    cote_finale REAL, cote_finale_tabac REAL, cote_reference REAL,
    position INTEGER,                    -- place à l'arrivée (NULL = non classé / non partant)
    incident TEXT, red_km TEXT,
    PRIMARY KEY (course_id, num)
);
CREATE INDEX IF NOT EXISTS ix_partants_cheval ON partants(cheval_id);
CREATE INDEX IF NOT EXISTS ix_partants_jockey ON partants(jockey_key);
CREATE INDEX IF NOT EXISTS ix_partants_entraineur ON partants(entraineur_key);

CREATE TABLE IF NOT EXISTS rapports (
    course_id TEXT NOT NULL, type_pari TEXT NOT NULL, combinaison TEXT NOT NULL,
    dividende_1e REAL,                   -- dividende pour 1 € misé
    PRIMARY KEY (course_id, type_pari, combinaison)
);

-- Rapports complets (ordre, désordre, bonus, Multi en 4/5/6/7…) : une ligne par rapport payé.
-- `rapports` ci-dessus garde une ligne par combinaison (suffisant pour le simple gagnant / placé).
CREATE TABLE IF NOT EXISTS rapports_detail (
    course_id TEXT NOT NULL, type_pari TEXT NOT NULL, rang INTEGER NOT NULL, libelle TEXT,
    combinaison TEXT NOT NULL, dividende_1e REAL,       -- dividende pour 1 € misé
    PRIMARY KEY (course_id, type_pari, rang, combinaison)
);

-- Sélections par pari figées AVANT le départ (source 'direct'), ou reconstituées sur le passé
-- sans fuite (source 'reconstitue'), pour le suivi de fiabilité. Jamais réécrites (INSERT OR IGNORE).
CREATE TABLE IF NOT EXISTS selections_figees (
    course_id TEXT PRIMARY KEY,
    fige_a INTEGER NOT NULL, source TEXT NOT NULL, modele_version TEXT,
    groupe TEXT, voyant TEXT, quinte INTEGER,
    selections TEXT NOT NULL,            -- JSON [{titre, type, nums}]
    favoris TEXT NOT NULL                -- JSON numéros classés par cote croissante
);

-- Instantanés de cotes AVANT départ (horodatés) : base du bilan honnête
CREATE TABLE IF NOT EXISTS cotes_snapshots (
    course_id TEXT NOT NULL, pris_a INTEGER NOT NULL,   -- ms epoch
    minutes_avant INTEGER, num INTEGER NOT NULL,
    cote REAL, cote_tabac REAL, statut TEXT,
    PRIMARY KEY (course_id, pris_a, num)
);

-- Prédictions figées avant le départ (jamais réécrites)
CREATE TABLE IF NOT EXISTS predictions (
    course_id TEXT PRIMARY KEY,
    fige_a INTEGER NOT NULL, minutes_avant INTEGER,
    modele_version TEXT NOT NULL,
    probas TEXT NOT NULL,                -- JSON {num: {p_modele, p_marche, cote}}
    choix_modele INTEGER, choix_favori INTEGER, choix_value INTEGER
);

CREATE TABLE IF NOT EXISTS sante (
    ts INTEGER NOT NULL, niveau TEXT NOT NULL, source TEXT, message TEXT
);
CREATE INDEX IF NOT EXISTS ix_sante_ts ON sante(ts);

CREATE TABLE IF NOT EXISTS meta (cle TEXT PRIMARY KEY, valeur TEXT);
"""


def connect(path: str = DB_PATH) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def init(path: str = DB_PATH) -> None:
    con = connect(path)
    try:
        con.executescript(SCHEMA)
        con.commit()
    finally:
        con.close()


@contextmanager
def session(path: str = DB_PATH):
    con = connect(path)
    try:
        yield con
        con.commit()
    finally:
        con.close()


def sauvegarde_gz(dest: str, source: str = DB_PATH) -> str:
    """Copie cohérente de la base (API de sauvegarde SQLite, sûre pendant l'écriture), compressée en gzip dans
    `dest`. Fichiers intermédiaires cachés (« . ») puis renommage : jamais de copie à moitié écrite sous le nom
    final. La copie compressée est relue entièrement (somme de contrôle gzip) avant d'être validée."""
    import gzip
    import os
    import shutil
    dossier, nom = os.path.split(dest)
    brut, part = os.path.join(dossier, f".{nom}.tmp"), os.path.join(dossier, f".{nom}.part")
    try:
        src, dst = sqlite3.connect(source, timeout=60), sqlite3.connect(brut)
        try:
            with dst:
                src.backup(dst)
        finally:
            src.close()
            dst.close()
        with open(brut, "rb") as fi, gzip.open(part, "wb", compresslevel=6) as fo:
            shutil.copyfileobj(fi, fo, 1024 * 1024)
        with gzip.open(part, "rb") as f:            # contrôle : lève une erreur si le fichier est abîmé
            while f.read(4 * 1024 * 1024):
                pass
        os.replace(part, dest)
        return dest
    finally:
        for f in (brut, part):
            if os.path.exists(f):
                os.remove(f)


def log_sante(con: sqlite3.Connection, niveau: str, source: str, message: str) -> None:
    import time
    con.execute("INSERT INTO sante(ts, niveau, source, message) VALUES (?,?,?,?)",
                (int(time.time() * 1000), niveau, source, message[:1000]))
