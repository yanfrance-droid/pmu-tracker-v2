"""Météo et terrain : % réel de places (valeur du cheval, sans regarder les parieurs) et × = réel / attendu d'après la
cote (la cote en tient-elle déjà compte ?).
- Trot : déferré ou ferré, selon la pluie et la température (prévision PMU de la réunion).
- Plat et obstacle : chevaux déjà placés (ou jamais placés) sur le même type de terrain que le jour J.
Recherche avant le 1er août 2026, contrôle après. Courses d'au moins 8 partants avec cotes. Lecture seule.
Usage : PYTHONPATH=. python outils/etude_meteo_terrain.py"""
from collections import defaultdict

import numpy as np

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from test_plus_value import meteo, variables  # noqa: E402
from pmutracker import db  # noqa: E402
from pmutracker.features import DEFERRE, load_history  # noqa: E402

COUPURE = "2026-08-01"
BANDES = (3, 6, 10, 20, 40)
RNG = np.random.default_rng(37)


def bande(k):
    return next((i for i, b in enumerate(BANDES) if k < b), len(BANDES))


def main():
    V, met, obs = variables(), meteo(), []
    with db.session() as con:
        for c, ps in load_history(con):
            g = c.get("groupe")
            actifs = [p for p in ps if p.get("statut") != "NON_PARTANT"]
            if g not in ("TROT", "PLAT", "OBSTACLE") or not (c["arrivee_definitive"] and len(actifs) >= 8 and all(
                    p.get("cote_finale") and p["cote_finale"] > 1 for p in actifs)):
                continue
            pluie, temp = met.get((c["jour"], c.get("reunion")), (None, None))
            inv = {p["num"]: 1 / p["cote_finale"] for p in actifs}
            tot = sum(inv.values())
            for p in actifs:
                v = V.get((c["course_id"], p["num"]), {})
                d = p.get("ferrure") in DEFERRE
                sig = []
                if g == "TROT" and pluie is not None:
                    fer = "Déferré" if d else "Ferré"
                    sig.append(f"{fer}, pluie" if pluie else f"{fer}, temps sec")
                    if temp is not None:
                        sig.append(f"{fer}, ≤ 5 °C" if temp <= 5 else f"{fer}, 6-24 °C" if temp < 25 else f"{fer}, ≥ 25 °C")
                for k, lib in (("lourd", "terrain lourd"), ("psf", "PSF"), ("bon", "bon terrain"), ("pluie", "sous la pluie")):
                    if v.get(f"apte_{k}"):
                        sig.append(f"Déjà placé sur {lib}, {lib} ce jour")
                    if v.get(f"inapte_{k}"):
                        sig.append(f"Jamais placé sur {lib} (≥ 2 essais), {lib} ce jour")
                k = p["cote_finale"]
                obs.append({"per": "A" if c["jour"] < COUPURE else "B", "groupe": g, "b": bande(k), "pm": inv[p["num"]] / tot,
                            "gagne": p.get("position") == 1, "place": p.get("position") is not None and p["position"] <= 3,
                            "sig": sig})
    ref = defaultdict(list)
    for o in obs:
        ref[o["per"], o["groupe"], o["b"]].append(o["place"])
    ref = {k: np.mean(v) for k, v in ref.items()}

    def ic(x, e):
        idx = RNG.integers(0, len(x), size=(1000, len(x)))
        return np.percentile(x[idx].sum(1) / e[idx].sum(1), [2.5, 97.5])

    for g in ("TROT", "PLAT", "OBSTACLE"):
        O = [o for o in obs if o["groupe"] == g]
        print(f"\n=== {g} — % placé moyen {100 * np.mean([o['place'] for o in O]):.0f} %   (recherche / contrôle)")
        print(f"   {'indice':<62} {'% placé':>12}   {'gagne × cote':>14} {'IC':>12}   {'placé × cote':>14} {'IC':>12}   effectifs")
        for n in sorted({n for o in O for n in o["sig"]}):
            r = {}
            for per in "AB":
                s = [o for o in O if o["per"] == per and n in o["sig"]]
                if len(s) >= 100:
                    r[per] = (np.array([o["gagne"] for o in s], float), np.array([o["pm"] for o in s]),
                              np.array([o["place"] for o in s], float), np.array([ref[o["per"], g, o["b"]] for o in s]))
            if len(r) < 2:
                continue
            a, b = r["A"], r["B"]
            t = [np.concatenate([a[i], b[i]]) for i in range(4)]
            iw, ip = ic(t[0], t[1]), ic(t[2], t[3])
            xw = (a[0].sum() / a[1].sum(), b[0].sum() / b[1].sum())
            xp = (a[2].sum() / a[3].sum(), b[2].sum() / b[3].sum())
            st = lambda x, i: "★" if (i[0] > 1 or i[1] < 1) and (x[0] - 1) * (x[1] - 1) > 0 else " "
            print(f"   {n:<62} {100 * a[2].mean():4.0f} / {100 * b[2].mean():3.0f} %   ×{xw[0]:.2f} ×{xw[1]:.2f} [{iw[0]:.2f}-{iw[1]:.2f}]{st(xw, iw)}"
                  f"  ×{xp[0]:.2f} ×{xp[1]:.2f} [{ip[0]:.2f}-{ip[1]:.2f}]{st(xp, ip)}   {len(a[0])}/{len(b[0])}")
    print("\n★ = même sens sur les deux périodes et IC 95 % entièrement d'un côté de 1")


if __name__ == "__main__":
    main()
