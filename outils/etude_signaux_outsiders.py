"""Recherche de signaux sur les outsiders (cote 10 à 50) : un outsider qui a tel signal gagne-t-il plus souvent
que sa cote ne le dit, et rapporte-t-il ?  Sans fuite : pour une course du jour J, seules les courses < J comptent.
Recherche : avant le 1er août 2026 ; contrôle : à partir du 1er août (jamais regardé pendant la recherche).
Lecture seule de la base."""
import json
import sys
from collections import defaultdict, deque
from datetime import date
from itertools import combinations

import numpy as np

from pmutracker import db
from pmutracker.features import load_history

COUPURE = "2026-08-01"
LOURD = {"Lourd", "Très lourd", "Collant", "Très souple"}
DEFERRE = {"D4", "DA", "DP", "PA-DP", "DA-PP"}
RNG = np.random.default_rng(3)


def classe_terrain(t):
    if not t:
        return None
    if t.startswith("PSF"):
        return "PSF"
    return "LOURD" if t in LOURD else "AUTRE"


def taux(dq, jour, jours):
    while dq and (jour - dq[0][0]).days > jours:
        dq.popleft()
    n = len(dq)
    return (sum(g for _, g in dq) / n if n else 0.0), n


def main(sortie):
    chevaux = defaultdict(lambda: deque(maxlen=10))     # dernières courses : dict
    jock, entr = defaultdict(deque), defaultdict(deque)
    pending, jour_cour = [], None
    obs = []
    with db.session() as con:
        place = defaultdict(dict)
        for r in con.execute("SELECT course_id, combinaison, dividende_1e FROM rapports WHERE type_pari IN ('SIMPLE_PLACE','E_SIMPLE_PLACE')"):
            try:
                place[r[0]][int(r[1])] = r[2] or 0.0
            except ValueError:
                pass
        histo = load_history(con)
        for c, ps in histo:
            j = date.fromisoformat(c["jour"])
            if c["jour"] != jour_cour:                   # résultats de la veille intégrés en début de journée
                for jj, p, cc in pending:
                    run = {"jour": jj, "pos": p.get("position"), "jockey": p.get("jockey_key"), "alloc": cc.get("allocation") or 0,
                           "ferrure": p.get("ferrure"), "oeil": p.get("oeilleres"), "terrain": classe_terrain(cc.get("terrain")),
                           "dist": cc.get("distance") or 0, "hippo": cc.get("hippodrome_code"), "poids": p.get("poids")}
                    if p.get("cheval_id"):
                        chevaux[p["cheval_id"]].append(run)
                    g = int(p.get("position") == 1)
                    if p.get("jockey_key"):
                        jock[p["jockey_key"]].append((jj, g))
                    if p.get("entraineur_key"):
                        entr[p["entraineur_key"]].append((jj, g))
                pending, jour_cour = [], c["jour"]
            if not c["arrivee_definitive"]:
                continue
            actifs = [p for p in ps if p.get("statut") != "NON_PARTANT"]
            if len(actifs) < 5 or any(not p.get("cote_finale") or p["cote_finale"] <= 1 for p in actifs):
                for p in actifs:
                    pending.append((j, p, c))
                continue
            inv = {p["num"]: 1 / p["cote_finale"] for p in actifs}
            s_inv = sum(inv.values())
            tc = classe_terrain(c.get("terrain"))
            for p in actifs:
                k = p["cote_finale"]
                if 10 <= k <= 50:
                    runs = list(chevaux.get(p.get("cheval_id"), ()))
                    last = runs[-1] if runs else None
                    jw, jn = taux(jock[p["jockey_key"]], j, 90) if p.get("jockey_key") else (0, 0)
                    ew, en = taux(entr[p["entraineur_key"]], j, 30) if p.get("entraineur_key") else (0, 0)
                    top3 = lambda r: r["pos"] is not None and r["pos"] <= 3
                    allocs = [r["alloc"] for r in runs[-3:] if r["alloc"]]
                    sig = {
                        "PMU : changement de driver/jockey": p.get("driver_change") == 1,
                        "Driver/jockey en réussite (≥ 15 % sur 90 j)": jn >= 30 and jw >= 0.15,
                        "Nouveau driver/jockey en réussite": bool(last) and last["jockey"] != p.get("jockey_key") and jn >= 30 and jw >= 0.15,
                        "Entraîneur en forme (≥ 20 % sur 30 j)": en >= 10 and ew >= 0.20,
                        "Descente de catégorie (allocation ≤ 60 % des 3 dernières)": len(allocs) >= 2 and (c.get("allocation") or 0) <= 0.6 * np.mean(allocs),
                        "Montée de catégorie (≥ 150 %)": len(allocs) >= 2 and (c.get("allocation") or 0) >= 1.5 * np.mean(allocs),
                        "Rentrée après ≥ 60 jours": bool(last) and (j - last["jour"]).days >= 60,
                        "Rentrée + entraîneur en forme": bool(last) and (j - last["jour"]).days >= 60 and en >= 10 and ew >= 0.20,
                        "Œillères pour la 1re fois": bool(last) and (p.get("oeilleres") or "SANS_OEILLERES") != "SANS_OEILLERES" and (last["oeil"] or "SANS_OEILLERES") == "SANS_OEILLERES",
                        "Déferré, ne l'était pas la dernière fois": bool(last) and p.get("ferrure") in DEFERRE and last["ferrure"] not in DEFERRE,
                        "Terrain lourd, déjà placé sur lourd": tc == "LOURD" and any(top3(r) and r["terrain"] == "LOURD" for r in runs),
                        "PSF, déjà placé sur PSF": tc == "PSF" and any(top3(r) and r["terrain"] == "PSF" for r in runs),
                        "Déjà placé sur cet hippodrome": any(top3(r) and r["hippo"] == c.get("hippodrome_code") for r in runs),
                        "Déjà placé sur cette distance (± 100 m)": any(top3(r) and abs(r["dist"] - (c.get("distance") or 0)) <= 100 for r in runs),
                        "Placé à sa dernière course": bool(last) and top3(last),
                        "Fautif/non classé la dernière fois, placé avant": len(runs) >= 2 and runs[-1]["pos"] is None and top3(runs[-2]),
                        "Bonne corde (1 à 3)": p.get("place_corde") is not None and p["place_corde"] <= 3,
                        "Avis PMU positif": p.get("avis") == "POSITIF",
                        "Cote en forte baisse depuis le matin (≥ 30 %)": bool(p.get("cote_reference")) and k <= 0.7 * p["cote_reference"],
                        "Cote en hausse depuis le matin (≥ 30 %)": bool(p.get("cote_reference")) and k >= 1.3 * p["cote_reference"],
                        "Poids allégé de ≥ 2 kg (plat)": bool(last) and c.get("groupe") == "PLAT" and p.get("poids") and last["poids"] and p["poids"] <= last["poids"] - 2,
                    }
                    obs.append({"per": "A" if c["jour"] < COUPURE else "B", "groupe": c.get("groupe"),
                                "p": inv[p["num"]] / s_inv, "cote": k, "gagne": p.get("position") == 1,
                                "place": place.get(c["course_id"], {}).get(p["num"], 0.0), "a_place": c["course_id"] in place,
                                "sig": [n for n, v in sig.items() if v]})
                pending.append((j, p, c))
    noms = sorted({n for o in obs for n in o["sig"]})
    print(f"{len(obs)} outsiders (cote 10 à 50) ; recherche < {COUPURE} : {sum(o['per']=='A' for o in obs)}, contrôle : {sum(o['per']=='B' for o in obs)}")

    def stats(sel):
        n = len(sel)
        if not n:
            return None
        w = sum(o["gagne"] for o in sel)
        e = sum(o["p"] for o in sel)
        g = np.array([o["cote"] if o["gagne"] else 0.0 for o in sel])
        pl = [o for o in sel if o["a_place"]]
        gp = np.array([o["place"] for o in pl])
        return {"n": n, "victoires": w, "attendu": e, "rapport": w / e if e else None, "roi_g": g.mean() - 1,
                "roi_p": (gp.mean() - 1) if len(pl) else None, "g": g, "gp": gp}

    def ic(g, n_boot=2000):
        idx = RNG.integers(0, len(g), size=(n_boot, len(g)))
        r = g[idx].mean(1) - 1
        return float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))

    lignes = []
    cles = [(n,) for n in noms] + list(combinations(noms, 2))
    index = defaultdict(set)
    for i, o in enumerate(obs):
        for x in o["sig"]:
            index[x].add(i)
        index[("per", o["per"])].add(i)
        index[("grp", o["groupe"])].add(i)
    for cle in cles:
        commun = set.intersection(*(index[x] for x in cle))
        for grp in (None, "TROT", "PLAT", "OBSTACLE"):
            res = {}
            for per in "AB":
                ids = commun & index[("per", per)]
                if grp:
                    ids &= index[("grp", grp)]
                res[per] = stats([obs[i] for i in sorted(ids)])
            if res["A"] and res["A"]["n"] >= 200:
                lignes.append((cle, grp or "toutes", res))
    base = {per: stats([o for o in obs if o["per"] == per]) for per in "AB"}
    f = lambda x: "–" if x is None else f"{100*x:+.0f} %"
    print(f"\nRéférence, tous les outsiders : A gagne {base['A']['victoires']} pour {base['A']['attendu']:.0f} attendues, "
          f"gagnant {f(base['A']['roi_g'])}, placé {f(base['A']['roi_p'])} ; B gagnant {f(base['B']['roi_g'])}, placé {f(base['B']['roi_p'])}")
    testees = len(lignes)
    pos = [(c, g, r) for c, g, r in lignes if r["A"]["roi_g"] > 0 or (r["A"]["roi_p"] or -1) > 0]
    print(f"Cases testées (≥ 200 outsiders en recherche) : {testees} ; positives en recherche (gagnant ou placé) : {len(pos)}")
    tiennent = []
    for c, g, r in pos:
        b = r["B"]
        if not b or b["n"] < 80:
            continue
        for typ, cle_roi, cle_g in (("gagnant", "roi_g", "g"), ("placé", "roi_p", "gp")):
            if (r["A"][cle_roi] or -1) > 0 and (b[cle_roi] or -1) > 0:
                tout = np.concatenate([r["A"][cle_g], b[cle_g]])
                tiennent.append((c, g, typ, r, ic(tout)))
    print(f"... qui restent positives en contrôle : {len(tiennent)}")
    for c, g, typ, r, i in sorted(tiennent, key=lambda t: -t[4][0]):
        a, b = r["A"], r["B"]
        k = "roi_g" if typ == "gagnant" else "roi_p"
        print(f"  [{typ}] {' + '.join(c)} ({g}) : A {a['n']} chevaux {f(a[k])} (victoires {a['victoires']}/{a['attendu']:.0f} attendues) "
              f"· B {b['n']} {f(b[k])} ({b['victoires']}/{b['attendu']:.0f}) · IC [{f(i[0])} ; {f(i[1])}]")
    print("\nSignaux seuls (toutes disciplines) : victoires réelles / attendues d'après la cote, rendement gagnant")
    for c, g, r in lignes:
        if len(c) == 1 and g == "toutes":
            a, b = r["A"], r["B"]
            print(f"  {c[0]:<58} A {a['n']:>5} : {a['rapport']:.2f}× {f(a['roi_g']):>6} placé {f(a['roi_p']):>6}"
                  + (f" | B {b['n']:>5} : {b['rapport']:.2f}× {f(b['roi_g']):>6} placé {f(b['roi_p']):>6}" if b else ""))
    json.dump([{"signaux": c, "groupe": g, **{per: {k: v for k, v in (r[per] or {}).items() if k not in ("g", "gp")} for per in "AB"}}
               for c, g, r in lignes], open(sortie, "w", encoding="utf-8"), ensure_ascii=False, default=float)


if __name__ == "__main__":
    main(sys.argv[1])
