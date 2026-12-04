"""Contrôle de santé Docker.

    python -m pmutracker.healthcheck web        -> le site répond sur /healthz
    python -m pmutracker.healthcheck collector  -> le collecteur a donné signe de vie il y a moins de 5 min
"""
import sys
import time
import urllib.request


def main(role: str) -> int:
    if role == "web":
        with urllib.request.urlopen("http://127.0.0.1:8000/healthz", timeout=5) as r:
            return 0 if r.status == 200 else 1
    from . import db
    with db.session() as con:
        r = con.execute("SELECT valeur FROM meta WHERE cle='heartbeat'").fetchone()
    return 0 if r and time.time() - int(r[0]) < 300 else 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "web"))
    except Exception as e:  # noqa: BLE001
        print(e)
        sys.exit(1)
