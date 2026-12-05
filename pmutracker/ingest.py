"""Chargement de l'archive brute dans la base structurée (idempotent)."""
from __future__ import annotations

import logging
import os
import sqlite3
from datetime import date, datetime

from . import api, db, parsing
from .config import RAW_DIR

log = logging.getLogger("ingest")


def _upsert(con: sqlite3.Connection, table: str, row: dict) -> None:
    cols = ",".join(row)
    con.execute(f"INSERT OR REPLACE INTO {table} ({cols}) VALUES ({','.join('?' * len(row))})", list(row.values()))


def ingest_day(con: sqlite3.Connection, d: date, root: str = RAW_DIR) -> int:
    if not api.has_raw(root, d, "programme"):
        return 0
    prog = api.load_raw(root, d, "programme")
    n = 0
    for c in parsing.iter_courses(prog, d):
        _upsert(con, "courses", c)
        base = f"R{c['reunion']}C{c['course']}"
        if not api.has_raw(root, d, base + "_part"):
            continue
        part = api.load_raw(root, d, base + "_part")
        egag = api.load_raw(root, d, base + "_egag") if api.has_raw(root, d, base + "_egag") else None
        if not isinstance(part, dict):
            continue
        rows = parsing.parse_partants(part, egag, c["course_id"])
        # la position fiable vient de l'arrivée officielle de la course
        import json
        arr = json.loads(c["arrivee"])
        for r in rows:
            if c["arrivee_definitive"] and arr:
                r["position"] = arr.index(r["num"]) + 1 if r["num"] in arr else None
            _upsert(con, "partants", r)
        if api.has_raw(root, d, base + "_def"):
            defs = api.load_raw(root, d, base + "_def")
            for rp in parsing.parse_rapports(defs, c["course_id"]):
                _upsert(con, "rapports", rp)
            for rp in parsing.parse_rapports_detail(defs, c["course_id"]):
                _upsert(con, "rapports_detail", rp)
        n += 1
    return n


def ingest_all(root: str = RAW_DIR) -> int:
    db.init()
    total = 0
    with db.session() as con:
        for name in sorted(os.listdir(root)):
            if len(name) == 8 and name.isdigit():
                total += ingest_day(con, datetime.strptime(name, "%Y%m%d").date(), root)
                con.commit()
    return total


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("courses avec partants chargées :", ingest_all())
