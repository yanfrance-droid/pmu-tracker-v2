"""Remplissage de l'archive brute pour une plage de dates passées.

Usage : python -m pmutracker.backfill --days 183
Reprise possible à tout moment : ce qui est déjà archivé n'est pas retéléchargé.
"""
from __future__ import annotations

import argparse
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from . import api
from .config import RAW_DIR

log = logging.getLogger("backfill")


def courses_terminees(prog: dict):
    for r in prog["programme"].get("reunions", []):
        rn = r.get("numOfficiel")
        for c in r.get("courses", []):
            if c.get("arriveeDefinitive") and c.get("ordreArrivee"):
                yield rn, c.get("numOrdre")


def fetch_course(d: date, rn: int, cn: int, root: str = RAW_DIR) -> None:
    base = f"R{rn}C{cn}"
    if not api.has_raw(root, d, base + "_part"):
        api.save_raw(root, d, base + "_part", api.participants(d, rn, cn))
    if not api.has_raw(root, d, base + "_egag"):
        api.save_raw(root, d, base + "_egag", api.cotes_en_ligne(d, rn, cn))
    if not api.has_raw(root, d, base + "_def"):
        api.save_raw(root, d, base + "_def", api.rapports_definitifs(d, rn, cn))


def fetch_day(d: date, root: str = RAW_DIR, workers: int = 6, refresh_programme: bool = False) -> int:
    if refresh_programme or not api.has_raw(root, d, "programme"):
        api.save_raw(root, d, "programme", api.programme(d))
    prog = api.load_raw(root, d, "programme")
    todo = list(courses_terminees(prog))
    errors = 0

    def job(rc):
        nonlocal errors
        try:
            fetch_course(d, rc[0], rc[1], root)
        except api.PMUError as e:
            errors += 1
            log.warning("Course %s R%sC%s non récupérée : %s", d, rc[0], rc[1], e)

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(job, todo))
    return len(todo) - errors


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=183)
    p.add_argument("--end", type=str, default=None, help="AAAA-MM-JJ (défaut : hier)")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    end = date.fromisoformat(a.end) if a.end else date.today() - timedelta(days=1)
    for i in range(a.days):
        d = end - timedelta(days=i)
        try:
            n = fetch_day(d)
            log.info("%s : %d courses archivées", d, n)
        except api.PMUError as e:
            log.error("%s : programme indisponible (%s)", d, e)


if __name__ == "__main__":
    main()
